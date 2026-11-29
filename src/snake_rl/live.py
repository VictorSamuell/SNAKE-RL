"""Piloto visual experimental e servidor local de decisões, sem acesso ao teclado.

O transporte captura a imagem e executa a tecla retornada. O servidor apenas
analisa pixels e registra decisões. Uma perda de estado encerra a sessão.
"""

import argparse
from io import BytesIO
import json
import math
from pathlib import Path
import time

import numpy as np

from snake_rl.boards import PRESETS
from snake_rl.core import DIRECTIONS
from snake_rl.google_adapter import KEYS, inspect_arena
from snake_rl.planner import advance, choose_direction
from snake_rl.scoreboard import read_score
from snake_rl.vision import _eye_pairs


class VisualPilot:
    """Mantém corpo lógico com calibração explícita do atraso do desenho da cabeça."""

    def __init__(self, config, score_profile):
        """Exige configuração inicial registrada; não infere uma partida em andamento."""
        self.board = PRESETS[config["preset"]]
        self.rect = config["rect"]
        if config.get("speed") != "slow" or config["preset"] != "google-small":
            raise ValueError("Piloto calibrado somente para google-small na velocidade slow.")
        self.body = tuple(tuple(p) for p in config["initial_body"])
        if (len(self.body) != 3 or len(set(self.body)) != 3
                or any(len(p) != 2 or any(type(v) is not int for v in p)
                       or not 0 <= p[0] < self.board.width or not 0 <= p[1] < self.board.height
                       for p in self.body)
                or any(abs(a[0]-b[0])+abs(a[1]-b[1]) != 1
                       for a, b in zip(self.body, self.body[1:]))):
            raise ValueError("Corpo inicial precisa conter tres casas adjacentes distintas na arena.")
        self.direction = DIRECTIONS.index((self.body[0][0]-self.body[1][0],
                                           self.body[0][1]-self.body[1][1]))
        self.score_profile = score_profile
        self.offset = None
        self.score = 0
        self.food = None
        self.last_time = None
        self.last_seen = None
        self.last_command = self.direction
        self.moves = 0
        self.stopped = False
        self.max_gap = config.get("max_gap", .25)
        self.max_blind = config.get("max_blind", .35)
        if not all(isinstance(v, (float, int)) and math.isfinite(v) and 0 < v <= .5
                   for v in (self.max_gap, self.max_blind)):
            raise ValueError("Limites de captura precisam estar entre zero e 0.5 segundo.")
        self.decision_pending = False
        self.food_missing_since = None

    def stop(self, reason, **extra):
        """Uma falha é terminal; Escape permite ao transporte encerrar a partida."""
        self.stopped = True
        return {"status": "stopped", "reason": reason, "key": "Escape",
                "score": self.score, "moves": self.moves, **extra}

    def process(self, rgb, timestamp):
        """Escolhe uma tecla somente após validar o deslocamento observado e o placar."""
        if self.stopped:
            return {"status": "stopped", "reason": "session_already_stopped", "key": None}
        if (not math.isfinite(timestamp) or (self.last_time is not None
                and not 0 < timestamp-self.last_time <= self.max_gap)):
            return self.stop("capture_gap")
        self.last_time = timestamp
        reading = read_score(rgb, self.score_profile, max_score=self.board.area-3)
        if not reading["accepted"]:
            return self.stop("score_unreadable", score_reading=reading)
        score = reading["value"]
        inspection = inspect_arena(rgb, self.rect, self.board)
        x, y, width, height = self.rect
        eyes = _eye_pairs(rgb[y:y+height, x:x+width].astype(np.int16),
                         width/self.board.width, height/self.board.height)
        direction = eyes[0]["direction_candidate"] if len(eyes) == 1 else None
        if len(eyes) == 1:
            expected_axis = "horizontal" if self.last_command % 2 else "vertical"
            if self.offset is not None and eyes[0].get("movement_axis") == expected_axis:
                direction = self.last_command
            elif self.offset is not None and eyes[0].get("movement_axis") == (
                    "horizontal" if self.direction % 2 else "vertical"):
                direction = self.direction
        if len(eyes) != 1 or direction is None:
            if self.last_seen is not None and timestamp-self.last_seen <= self.max_blind:
                return {"status": "waiting_for_eyes", "key": None, "score": score}
            return self.stop("eyes_unavailable")
        eye = eyes[0]
        forward = np.asarray(DIRECTIONS[direction])
        side = np.asarray((-forward[1], forward[0]))
        center = np.asarray(eye["center_cells"])
        if self.offset is None:
            if score != 0 or direction != self.direction:
                return self.stop("not_at_configured_start")
            offset = center-np.asarray(self.body[0])-.5
            self.offset = (float(offset @ forward), float(offset @ side))
            if not -1.15 <= self.offset[0] <= -.75 or abs(self.offset[1]) > .20:
                return self.stop("initial_pose_mismatch", offset=list(self.offset))
            head = self.body[0]
            changed = True
        else:
            position = center-self.offset[0]*forward-self.offset[1]*side-.5
            axis = 0 if forward[0] else 1
            other = 1-axis
            head_values = [0, 0]
            # Tolera ruído no cruzamento; saltos só passam pela hipótese limitada abaixo.
            head_values[axis] = (math.floor(position[axis]+.025) if forward[axis] > 0
                                 else math.ceil(position[axis]-.025))
            head_values[other] = round(float(position[other]))
            if abs(position[other]-head_values[other]) > .22:
                if timestamp-self.last_seen <= self.max_blind:
                    return {"status": "waiting_for_turn", "key": None, "score": score}
                return self.stop("uncalibrated_turn")
            head = tuple(head_values)
            changed = head != self.body[0]
            if changed:
                delta = (head[0]-self.body[0][0], head[1]-self.body[0][1])
                distance = abs(delta[0])+abs(delta[1])
                commanded = DIRECTIONS[self.last_command]
                previous = DIRECTIONS[self.direction]
                steps = [delta] if delta in DIRECTIONS else []
                if distance == 2 and timestamp-self.last_seen <= self.max_blind:
                    if delta == (2*commanded[0], 2*commanded[1]):
                        steps = [commanded, commanded]
                    elif delta == (previous[0]+commanded[0], previous[1]+commanded[1]):
                        steps = [previous, commanded]
                if not steps:
                    return self.stop("missed_move", head=list(head), old_head=list(self.body[0]))
                if not 0 <= head[0] < self.board.width or not 0 <= head[1] < self.board.height:
                    return self.stop("head_outside_board")
                body, expected_score = self.body, self.score
                for step in steps:
                    target = (body[0][0]+step[0], body[0][1]+step[1])
                    expected_score += int(target == self.food)
                    body = advance(body, target, self.food)
                    if body is None:
                        return self.stop("body_collision")
                if score != expected_score:
                    return self.stop("score_transition_mismatch", observed_score=score,
                                     head=list(head), previous_food=self.food)
                self.body = body
                self.score = score
                self.moves += distance
                self.direction = DIRECTIONS.index(step)
            elif score != self.score:
                # O cabeçalho pode mudar antes da animação; não decide até a posição acompanhar.
                if timestamp-self.last_seen > self.max_blind:
                    return self.stop("score_without_confirmed_head")
                return {"status": "waiting_for_head", "key": None, "score": score}
        self.last_seen = timestamp
        if len(self.body) == self.board.area:
            return self.stop("board_filled")
        self.decision_pending = self.decision_pending or changed
        foods = inspection["food_candidates"]
        if len(foods) != 1:
            if self.food_missing_since is None:
                self.food_missing_since = timestamp
            if timestamp-self.food_missing_since > self.max_blind:
                return self.stop("food_unavailable")
            return {"status": "waiting_for_food", "key": None, "score": score}
        self.food_missing_since = None
        self.food = tuple(foods[0])
        if not self.decision_pending:
            return {"status": "duplicate", "key": None, "score": score, "moves": self.moves}
        candidate, reason = choose_direction(self.body, self.food, self.direction, self.board)
        # A animação está atrás da atualização lógica. Planeja a curva para a
        # próxima casa enquanto a tecla ainda pode entrar na fila do jogo.
        dx, dy = DIRECTIONS[self.direction]
        ahead = (self.body[0][0]+dx, self.body[0][1]+dy)
        if 0 <= ahead[0] < self.board.width and 0 <= ahead[1] < self.board.height:
            predicted = advance(self.body, ahead, self.food)
            if predicted is not None and ahead != self.food:
                candidate, reason = choose_direction(predicted, self.food, self.direction, self.board)
        if candidate is None:
            return self.stop(reason)
        key = KEYS[candidate]
        # Apenas a primeira seta inicia o jogo; depois basta enviar mudanças de rumo.
        send = self.moves == 0 or candidate != self.last_command
        self.last_command = candidate
        self.decision_pending = False
        if self.moves == 0:
            # A tela inicial está parada; processamento antes da primeira tecla
            # não é um intervalo perdido de uma partida já em movimento.
            self.last_time = None
        return {"status": "decision", "key": key if send else None, "policy": "bfs_tail_escape",
                "reason": reason, "head": list(head), "body": [list(p) for p in self.body],
                "food": list(self.food), "direction": self.direction, "chosen_direction": candidate,
                "score": score, "moves": self.moves, "eye_center": eye["center_cells"]}


def serve_files(config, profile, out, seconds=120):
    """Troca arquivos atômicos com um capturador, sem depender de acesso à rede."""
    from PIL import Image
    out.mkdir(parents=True, exist_ok=False)
    pilot = VisualPilot(config, profile)
    (out/"config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    (out/"ready").write_text("ready", encoding="utf-8")
    print(f"READY files {out.resolve()}", flush=True)
    deadline, last_id = time.monotonic()+seconds, -1
    while time.monotonic() < deadline and not (out/"stop.signal").exists():
        try:
            request = json.loads((out/f"request-{last_id+1}.json").read_text(encoding="utf-8"))
        except (FileNotFoundError, PermissionError):
            time.sleep(.002)
            continue
        if request["id"] <= last_id:
            time.sleep(.002)
            continue
        last_id = request["id"]
        started = time.perf_counter()
        payload = (out/"frame.jpg").read_bytes()
        (out/f"{last_id:05}.jpg").write_bytes(payload)
        try:
            with Image.open(BytesIO(payload)) as capture:
                rgb = np.asarray(capture.convert("RGB"))
            result = pilot.process(rgb, request["timestamp"])
        except (ValueError, TypeError) as error:
            result = pilot.stop("invalid_capture", detail=str(error))
        result.update(frame=last_id, processing_seconds=time.perf_counter()-started)
        with (out/"events.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(result)+"\n")
        temporary = out/f"response-{last_id}.tmp"
        temporary.write_text(json.dumps(result), encoding="utf-8")
        # No Windows, um leitor pode manter o destino aberto por poucos ms.
        for attempt in range(50):
            try:
                temporary.replace(out/f"response-{last_id}.json")
                break
            except PermissionError:
                time.sleep(.002)
        else:
            raise RuntimeError("Nao foi possivel publicar a resposta do controlador.")
        if result["status"] == "stopped":
            return


def main():
    """Inicia serviço local de decisões; o cliente é responsável pelo navegador."""
    parser = argparse.ArgumentParser(description="Piloto visual experimental (servidor sem teclado)")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--score-profile", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=120)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    profile = json.loads(args.score_profile.read_text(encoding="utf-8"))
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds precisa ser positivo e finito")
    serve_files(config, profile, args.out, args.seconds)


if __name__ == "__main__":
    main()
