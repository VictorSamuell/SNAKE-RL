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
from snake_rl.core import DIRECTIONS, TURNS
from snake_rl.observation import encode_observation
from snake_rl.google_adapter import KEYS, inspect_arena
from snake_rl.planner import advance, choose_direction, GoogleCyclePlanner
from snake_rl.scoreboard import read_score
from snake_rl.vision import _eye_pairs, _pixel_nose_pairs


class VisualPilot:
    """Mantém corpo lógico com calibração explícita do atraso do desenho da cabeça."""

    def __init__(self, config, score_profile, *, policy=None):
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
        self.last_move_time = None
        self.appearance = config.get("appearance", "standard")
        if self.appearance not in ("standard", "pixel"):
            raise ValueError("Aparencia precisa ser standard ou pixel.")
        self.last_command = self.direction
        self.moves = 0
        self.idle_steps = 0
        self.stopped = False
        self.max_gap = config.get("max_gap", .25)
        self.max_blind = config.get("max_blind", .35)
        if not all(isinstance(v, (float, int)) and math.isfinite(v) and 0 < v <= limit
                   for v, limit in ((self.max_gap, .5), (self.max_blind, 1.0))):
            raise ValueError("Intervalo maximo: 0.5 segundo; ocultacao maxima: 1 segundo.")
        self.decision_pending = False
        self.food_missing_since = None
        self.anticipate_one_cell = config.get("anticipate_one_cell", True)
        self.min_turn_interval = config.get("min_turn_interval", 0)
        self.last_key_time = -math.inf
        self.min_turn_progress = config.get("min_turn_progress", .5)
        self.position_lead = config.get("position_lead", .025)
        self.moving_offset = config.get("moving_offset")
        if self.moving_offset is not None and (type(self.moving_offset) not in (int, float)
                or not math.isfinite(self.moving_offset) or not -1.2 <= self.moving_offset <= -.5):
            raise ValueError("moving_offset precisa estar entre -1.2 e -0.5.")
        for name, value, upper in (("min_turn_interval", self.min_turn_interval, .5),
                                   ("min_turn_progress", self.min_turn_progress, 1),
                                   ("position_lead", self.position_lead, .5)):
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= upper:
                raise ValueError(f"{name} precisa estar entre 0 e {upper}.")
        self.max_recovery_steps = config.get("max_recovery_steps", 2)
        if type(self.max_recovery_steps) is not int or not 1 <= self.max_recovery_steps <= 6:
            raise ValueError("Recuperacao precisa estar entre 1 e 6 passos.")
        self.agent = config.get("agent", "bfs")
        if self.agent not in ("bfs", "cycle", "dqn"):
            raise ValueError("Agente visual precisa ser bfs, cycle ou dqn.")
        if (self.agent == "dqn") != callable(policy):
            raise ValueError("O agente dqn exige uma politica carregada; bfs/cycle nao recebem modelo.")
        self.policy = policy
        self.cycle = GoogleCyclePlanner(self.board) if self.agent == "cycle" else None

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
        if self.last_move_time is not None and timestamp-self.last_move_time > 1.0:
            return self.stop("motion_stalled")
        reading = read_score(rgb, self.score_profile, max_score=self.board.area-3)
        if not reading["accepted"]:
            return self.stop("score_unreadable", score_reading=reading)
        score = reading["value"]
        inspection = inspect_arena(rgb, self.rect, self.board)
        if self.offset is not None and self.food is None and score == self.score:
            # A nova fruta pode aparecer enquanto a cabeça ainda gira. Sua leitura
            # independe da confirmação da curva e não deve ser descartada nesse período.
            visible_food = [p for p in inspection["food_candidates"] if tuple(p) not in self.body]
            if len(visible_food) == 1:
                self.food = tuple(visible_food[0])
        if self.offset is not None and score != self.score:
            if score != self.score+1 or self.food is None:
                return self.stop("unexpected_score_change", observed_score=score)
            # O crescimento confirma a chegada à fruta conhecida, mesmo que a
            # animação de comer esconda os olhos. Aceita somente uma rota possível.
            current, command = DIRECTIONS[self.direction], DIRECTIONS[self.last_command]
            paths = set()
            for count in range(1, self.max_recovery_steps+1):
                paths.add((current,)*count)
                paths.add((command,)*count)
                paths.add((current,)+(command,)*(count-1))
            candidates = []
            for steps in paths:
                body = self.body
                for step in steps:
                    target = (body[0][0]+step[0], body[0][1]+step[1])
                    if not 0 <= target[0] < self.board.width or not 0 <= target[1] < self.board.height:
                        body = None
                        break
                    body = advance(body, target, self.food)
                    if body is None:
                        break
                if body is not None and body[0] == self.food and len(body) == len(self.body)+1:
                    candidates.append((body, steps))
            if len(candidates) != 1:
                return self.stop("ambiguous_growth_path", observed_score=score)
            self.body, steps = candidates[0]
            self.moves += len(steps)
            self.idle_steps = 0  # Esta recuperação termina exatamente na fruta.
            self.direction = DIRECTIONS.index(steps[-1])
            self.score = score
            self.food = None
            result = self._decide(inspection, timestamp, True, None)
            result["position_source"] = "score_and_unique_path_to_known_food"
            return result
        x, y, width, height = self.rect
        arena = rgb[y:y+height, x:x+width].astype(np.int16)
        eyes = _eye_pairs(arena, width/self.board.width, height/self.board.height)
        if not eyes and self.appearance == "pixel" and self.offset is not None:
            noses = _pixel_nose_pairs(arena, width/self.board.width, height/self.board.height)
            if len(noses) == 1:
                marker = noses[0]
                expected_axis = "horizontal" if self.last_command % 2 else "vertical"
                facing = self.last_command if marker["movement_axis"] == expected_axis else self.direction
                if marker["movement_axis"] == ("horizontal" if facing % 2 else "vertical"):
                    # A narina fica 0.675 casa à frente do centro dos olhos neste
                    # desenho. Converte o marcador à mesma referência calibrada.
                    marker["center_cells"] = (np.asarray(marker["center_cells"])
                                               -.675*np.asarray(DIRECTIONS[facing])).tolist()
                    marker["direction_candidate"] = facing
                    eyes = [marker]
        direction = eyes[0]["direction_candidate"] if len(eyes) == 1 else None
        if len(eyes) == 1:
            expected_axis = "horizontal" if self.last_command % 2 else "vertical"
            if self.offset is not None and self.last_command != self.direction:
                # Os olhos giram antes de a cabeça sair da casa da curva. Só o
                # novo eixo não prova movimento: exige a margem espacial configurada.
                commanded_vector = np.asarray(DIRECTIONS[self.last_command])
                progress = (np.asarray(eyes[0]["center_cells"])
                            -np.asarray(self.body[0])-.5) @ commanded_vector
                if progress < self.min_turn_progress:
                    if timestamp-self.last_seen <= self.max_blind:
                        return {"status": "waiting_for_turn", "key": None, "score": score}
                    return self.stop("turn_not_confirmed")
            if (self.offset is not None and self.last_command != self.direction
                    and eyes[0].get("movement_axis") != expected_axis):
                # Durante a rotação, arredondar a orientação antiga inventava uma
                # casa além do ponto da curva. Aguarda a confirmação do novo eixo.
                if timestamp-self.last_seen <= self.max_blind:
                    return {"status": "waiting_for_turn", "key": None, "score": score}
                return self.stop("turn_not_confirmed")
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
            offset = self.offset[0] if self.moving_offset is None else self.moving_offset
            position = center-offset*forward-self.offset[1]*side-.5
            axis = 0 if forward[0] else 1
            other = 1-axis
            head_values = [0, 0]
            # Tolera ruído no cruzamento; saltos só passam pela hipótese limitada abaixo.
            head_values[axis] = (math.floor(position[axis]+self.position_lead) if forward[axis] > 0
                                 else math.ceil(position[axis]-self.position_lead))
            head_values[other] = round(float(position[other]))
            if (self.last_command != self.direction
                    and head_values[other] != self.body[0][other]):
                # Ao girar, os olhos podem assumir o novo eixo antes de chegar
                # à linha/coluna da curva. Não transforma essa diagonal da
                # animação em deslocamento lógico nem inventa uma casa lateral.
                if timestamp-self.last_seen <= self.max_blind:
                    return {"status": "waiting_for_turn", "key": None, "score": score}
                return self.stop("turn_alignment_lost")
            if abs(position[other]-head_values[other]) > .22:
                if timestamp-self.last_seen <= self.max_blind:
                    return {"status": "waiting_for_turn", "key": None, "score": score}
                return self.stop("uncalibrated_turn")
            head = tuple(head_values)
            if (direction == self.direction == self.last_command
                    and head == self.body[1]):
                # A pose inicial e a animação após comer podem ficar uma casa
                # atrás do estado já confirmado. A cobra não pode andar de ré.
                # Aguarda sem alterar corpo/teclas; o watchdog de um segundo
                # continua contando desde o último movimento confirmado.
                return {"status": "waiting_for_start" if self.moves == 0 else "waiting_for_animation",
                        "key": None, "score": score}
            changed = head != self.body[0]
            if changed:
                delta = (head[0]-self.body[0][0], head[1]-self.body[0][1])
                distance = abs(delta[0])+abs(delta[1])
                commanded = DIRECTIONS[self.last_command]
                previous = DIRECTIONS[self.direction]
                steps = [delta] if delta in DIRECTIONS else []
                if 2 <= distance <= self.max_recovery_steps and timestamp-self.last_seen <= self.max_blind:
                    if delta == (distance*commanded[0], distance*commanded[1]):
                        steps = [commanded]*distance
                    elif delta == (previous[0]+(distance-1)*commanded[0],
                                   previous[1]+(distance-1)*commanded[1]):
                        steps = [previous]+[commanded]*(distance-1)
                if not steps:
                    return self.stop("missed_move", head=list(head), old_head=list(self.body[0]))
                if not 0 <= head[0] < self.board.width or not 0 <= head[1] < self.board.height:
                    return self.stop("head_outside_board")
                body, expected_score = self.body, self.score
                idle_steps = self.idle_steps
                for step in steps:
                    target = (body[0][0]+step[0], body[0][1]+step[1])
                    expected_score += int(target == self.food)
                    idle_steps = 0 if target == self.food else idle_steps+1
                    body = advance(body, target, self.food)
                    if body is None:
                        return self.stop("body_collision")
                if score != expected_score:
                    # Cabeçalho e interpolação podem cruzar a casa em frames
                    # diferentes. Não confirma corpo nem envia tecla nesse intervalo.
                    if (self.score <= score <= self.score+1
                            and abs(score-expected_score) == 1
                            and timestamp-self.last_seen <= self.max_blind):
                        return {"status": "waiting_for_score", "key": None,
                                "score": score, "expected_score": expected_score}
                    return self.stop("score_transition_mismatch", observed_score=score,
                                     head=list(head), previous_food=self.food)
                self.body = body
                self.score = score
                self.moves += distance
                self.idle_steps = idle_steps
                self.direction = DIRECTIONS.index(step)
            elif score != self.score:
                # O cabeçalho pode mudar antes da animação; não decide até a posição acompanhar.
                if timestamp-self.last_seen > self.max_blind:
                    return self.stop("score_without_confirmed_head")
                return {"status": "waiting_for_head", "key": None, "score": score}
        return self._decide(inspection, timestamp, changed, eye)

    def _decide(self, inspection, timestamp, changed, eye):
        """Escolhe a ação após confirmar posição e crescimento; não exige olhos ao comer."""
        score, head = self.score, self.body[0]
        self.last_seen = timestamp
        if changed:
            self.last_move_time = timestamp
        if len(self.body) == self.board.area:
            return self.stop("board_filled")
        if self.agent == "dqn" and self.idle_steps >= 4*self.board.area:
            return self.stop("model_idle_limit", idle_steps=self.idle_steps)
        self.decision_pending = self.decision_pending or changed
        foods = [p for p in inspection["food_candidates"] if tuple(p) not in self.body]
        food_pending = len(foods) != 1
        if len(foods) != 1:
            if self.food_missing_since is None:
                self.food_missing_since = timestamp
            if timestamp-self.food_missing_since > self.max_blind:
                return self.stop("food_unavailable")
            if self.agent == "dqn" or self.moves == 0 or not self.decision_pending:
                # A rede foi treinada com fruta conhecida. Não inventa a
                # observação nem troca silenciosamente a política por uma busca.
                return {"status": "waiting_for_food", "key": None, "score": score}
            # A maçã nasce com animação. Esperar por ela na borda deixa a cobra
            # bater na parede; usa uma saída legal já, sem inventar a próxima fruta.
            self.food = None
        else:
            self.food_missing_since = None
            self.food = tuple(foods[0])
        if not self.decision_pending:
            return {"status": "duplicate", "key": None, "score": score, "moves": self.moves}
        model_action = None
        if self.agent == "dqn":
            observation = encode_observation(self.board, self.body, self.food,
                                             self.direction, self.idle_steps)
            model_action = self.policy(observation)
            if (isinstance(model_action, (bool, np.bool_))
                    or not isinstance(model_action, (int, np.integer)) or model_action not in (0, 1, 2)):
                return self.stop("invalid_model_action")
            model_action = int(model_action)
            candidate, reason = (self.direction+TURNS[model_action]) % 4, "dqn_prediction"
            dx, dy = DIRECTIONS[candidate]
            target = (head[0]+dx, head[1]+dy)
            if (not 0 <= target[0] < self.board.width or not 0 <= target[1] < self.board.height
                    or advance(self.body, target, self.food) is None):
                # Para ao detectar uma escolha fatal; não salva a rede com outra
                # estratégia. O relatório atribui a interrupção à ação do modelo.
                return self.stop("model_proposed_collision", model_action=model_action,
                                 chosen_direction=candidate, head=list(head), body=list(self.body),
                                 food=list(self.food), direction=self.direction, idle_steps=self.idle_steps)
        else:
            candidate, reason = (self.cycle.choose(self.body, self.food, self.direction) if self.cycle
                                 else choose_direction(self.body, self.food, self.direction, self.board))
        if food_pending:
            reason = "food_pending_"+reason
        # A animação está atrás da atualização lógica. Planeja a curva para a
        # próxima casa enquanto a tecla ainda pode entrar na fila do jogo.
        dx, dy = DIRECTIONS[self.direction]
        ahead = (self.body[0][0]+dx, self.body[0][1]+dy)
        if (self.agent == "bfs" and self.anticipate_one_cell and 0 <= ahead[0] < self.board.width
                and 0 <= ahead[1] < self.board.height):
            predicted = advance(self.body, ahead, self.food)
            if predicted is not None and ahead != self.food:
                candidate, reason = choose_direction(predicted, self.food, self.direction, self.board)
        if candidate is None:
            return self.stop(reason)
        key = KEYS[candidate]
        # Apenas a primeira seta inicia o jogo; depois basta enviar mudanças de rumo.
        send = self.moves == 0 or candidate != self.last_command
        if send and timestamp-self.last_key_time < self.min_turn_interval:
            # Não sobrescreve uma curva ainda em animação com a próxima curva.
            return {"status": "waiting_for_key_slot", "key": None, "score": score}
        self.last_command = candidate
        self.decision_pending = False
        if self.moves == 0:
            # A tela inicial está parada; processamento antes da primeira tecla
            # não é um intervalo perdido de uma partida já em movimento.
            self.last_time = None
        if send:
            self.last_key_time = timestamp
        return {"status": "decision", "key": key if send else None,
                "policy": "dqn" if self.agent == "dqn" else "hamiltonian_cycle" if self.cycle else "bfs_tail_escape",
                "model_action": model_action, "idle_steps": self.idle_steps,
                "reason": reason, "head": list(head), "body": [list(p) for p in self.body],
                "food": list(self.food) if self.food is not None else None,
                "direction": self.direction, "chosen_direction": candidate,
                "score": score, "moves": self.moves,
                "position_source": eye.get("marker", "eyes") if eye is not None else None,
                "eye_center": eye["center_cells"] if eye is not None else None}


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
