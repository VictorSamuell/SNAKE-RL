"""Reconstrução temporal experimental, condicionada a uma calibração inicial.

Um desenho entre casas suspende a observação, sem inventar passos intermediários.
O corpo é uma hipótese propagada pelas regras e conferida contra pixels; não é
uma medição independente da ordem dos segmentos. Nenhuma tecla é enviada.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from snake_rl.boards import Board
from snake_rl.core import DIRECTIONS
from snake_rl.google_adapter import inspect_arena
from snake_rl.tracking import Frame, SnakeTracker, TrackingLost
from snake_rl.vision import _eye_pairs


class TemporalVision:
    """Mantém uma hipótese calibrada e impede decisões durante a interpolação."""

    def __init__(self, board, rect, max_capture_gap=.20, max_pending_seconds=.35, *, score_profile=None):
        """Separa atraso entre capturas do prazo para confirmar um estado discreto."""
        if any(not math.isfinite(v) or v <= 0 for v in (max_capture_gap, max_pending_seconds)):
            raise ValueError("Os limites de tempo devem ser positivos e finitos.")
        self.board, self.rect = board, rect
        self.max_capture_gap = max_capture_gap
        self.max_pending_seconds = max_pending_seconds
        self._tracker = SnakeTracker(board, max_gap_seconds=max_pending_seconds)
        self.last_capture = None
        self.settled = False
        self.offset = None
        self.last_position = None
        self.last_direction = None
        self.score_profile = score_profile

    def _resolve_score(self, rgb, supplied):
        """Com perfil ativo, só aceita placar dos pixels; não recorre ao valor posterior."""
        if self.score_profile is None:
            return supplied
        if supplied is not None:
            self._fail("external_score_conflicts_with_pixel_mode")
        from snake_rl.scoreboard import read_score
        reading = read_score(rgb, self.score_profile, max_score=self.board.area-3)
        if not reading["accepted"]:
            self._fail("unreadable_pixel_score:" + reading["reason"])
        return reading["value"]

    def _fail(self, reason):
        """Revoga também o acesso ao vetor antigo quando perde a calibração."""
        self.settled = False
        self._tracker.invalidate(reason)
        raise TrackingLost(reason)

    def _read(self, rgb, timestamp, score, clear):
        """Obtém olhos e cores, preservando a posição contínua da cabeça."""
        if not clear:
            self._fail("occluded_frame")
        if not math.isfinite(timestamp) or type(score) is not int or score < 0:
            self._fail("invalid_clock_or_score")
        inspection = inspect_arena(rgb, self.rect, self.board)
        x, y, width, height = self.rect
        eyes = _eye_pairs(rgb[y:y+height, x:x+width].astype(np.int16),
                         width/self.board.width, height/self.board.height)
        if len(eyes) != 1:
            self._fail("missing_or_multiple_eye_pairs")
        if eyes[0]["direction_candidate"] is None:
            self._fail("ambiguous_body_direction")
        food_cells = inspection["food_candidates"]
        if len(food_cells) > 1:
            self._fail("multiple_food_cells")
        food = tuple(food_cells[0]) if food_cells else None
        fractions = {(c["x"], c["y"]): c["snake_fraction"] for c in inspection["cells"]}
        return eyes[0], food, fractions

    def _check_body(self, body, direction, fractions):
        """Exige azul em cada segmento e recusa azul fora do contorno previsto.

        Cabeça/cauda podem ser arredondadas. Uma pequena sobra na frente da
        cabeça ou atrás da cauda é tolerada, mas nunca vira um segmento novo.
        Os limiares são heurísticos da aparência azul, não regras do jogo.
        """
        for index, cell in enumerate(body):
            minimum = .15 if index in (0, len(body)-1) else .55
            if fractions.get(cell, 0) < minimum:
                self._fail("missing_visual_body_support")
        dx, dy = DIRECTIONS[direction]
        head, tail, before_tail = body[0], body[-1], body[-2]
        spill = {(head[0]+dx, head[1]+dy),
                 (2*tail[0]-before_tail[0], 2*tail[1]-before_tail[1])}
        occupied = set(body)
        for cell, fraction in fractions.items():
            if cell not in occupied and fraction > .08:
                if cell not in spill or fraction > .45:
                    self._fail("unexplained_blue_pixels")

    def initialize(self, rgb, *, timestamp, score=None, ordered_body, idle_steps=0, clear=True):
        """Calibra olhos contra um corpo inicial declarado pelo operador ou fixture."""
        self.settled = False
        self._tracker.invalidate("initializing")
        self.last_capture = None
        try:
            score = self._resolve_score(rgb, score)
            eyes, food, fractions = self._read(rgb, timestamp, score, clear)
            body = tuple(tuple(point) for point in ordered_body)
            if not body:
                self._fail("missing_initial_body")
            frame = Frame(timestamp, body[0], frozenset(body), food, score)
            self._tracker.initialize(frame, body, idle_steps)
            direction = self._tracker.direction
            if eyes["direction_candidate"] != direction:
                self._fail("initial_eye_direction_mismatch")
            offset = np.asarray(eyes["center_cells"]) - np.asarray(body[0]) - .5
            if np.max(np.abs(offset)) > .25:
                self._fail("initial_head_outside_calibration_tolerance")
            forward = np.asarray(DIRECTIONS[direction])
            side = np.asarray((-forward[1], forward[0]))
            self.offset = (float(offset @ forward), float(offset @ side))
            self._check_body(body, direction, fractions)
            self.last_position = np.asarray(body[0], dtype=float)
            self.last_direction = direction
            self.last_capture, self.settled = timestamp, True
            return self._report("initialized", eyes)
        except (ValueError, TypeError, IndexError):
            self.settled = False
            self._tracker.invalidate("initialization_failed")
            raise

    def _report(self, status, eyes, progress=None):
        """Distingue hipótese reconstruída de evidência suficiente para jogar online."""
        return {"status": status, "moves": self._tracker.moves,
                "body_hypothesis": [list(p) for p in self._tracker.snake],
                "eye_center_cells": eyes["center_cells"], "progress_cells": progress,
                "observation_available": self.settled,
                "decision_due": status == "move_confirmed" and not self._tracker.won,
                "score_source": "same_image_pixels" if self.score_profile is not None else "supplied",
                "last_confirmed_score": self._tracker.last_frame.score,
                "ready_for_online_control": False}

    def observe(self, rgb, *, timestamp, score=None, clear=True):
        """Confirma no máximo um passo; interpolação suspende acesso à observação."""
        self.settled = False
        try:
            if not self._tracker.synced:
                self._fail("explicit_reinitialization_required")
            score = self._resolve_score(rgb, score)
            if (not math.isfinite(timestamp) or timestamp <= self.last_capture
                    or timestamp-self.last_capture > self.max_capture_gap):
                self._fail("invalid_capture_interval")
            if timestamp-self._tracker.last_frame.timestamp > self.max_pending_seconds:
                self._fail("pending_movement_timeout")
            eyes, food, fractions = self._read(rgb, timestamp, score, clear)
            self.last_capture = timestamp
            direction = eyes["direction_candidate"]
            forward = np.asarray(DIRECTIONS[direction])
            side = np.asarray((-forward[1], forward[0]))
            # O viés do desenho gira junto com a cabeça ao mudar de direção.
            offset = self.offset[0]*forward + self.offset[1]*side
            position = np.asarray(eyes["center_cells"]) - .5 - offset
            delta = position - np.asarray(self._tracker.snake[0])
            progress, lateral = float(delta @ forward), float(delta @ side)
            if abs(lateral) > .16 or progress < -.16 or progress > 1.16:
                self._fail("head_jump_or_uncalibrated_turn")
            if (direction == self.last_direction
                    and float((position-self.last_position) @ forward) < -.16):
                self._fail("head_motion_regressed")
            self.last_position, self.last_direction = position, direction
            # A folga numérica só corrige arredondamento de floats, não antecipa o passo.
            moving = progress >= 1-1e-9
            if (.16 < progress and not moving) or (not moving and direction != self._tracker.direction):
                return self._report("interpolating", eyes, progress)
            head = self._tracker.snake[0]
            if moving:
                head = (head[0]+int(forward[0]), head[1]+int(forward[1]))
            old = self._tracker.last_frame
            growing = moving and head == old.food
            body = ((head,) + (self._tracker.snake if growing else self._tracker.snake[:-1])
                    if moving else self._tracker.snake)
            self._check_body(body, direction, fractions)
            self._tracker.update(Frame(timestamp, head, frozenset(body), food, score))
            self.settled = True
            return self._report(self._tracker.reason, eyes, progress)
        except (ValueError, TypeError, IndexError):
            self.settled = False
            self._tracker.invalidate("temporal_tracking_failed")
            raise

    def observation(self):
        """Bloqueia o vetor antigo enquanto a cabeça está entre casas."""
        if not self.settled:
            raise TrackingLost("observation_unavailable_during_motion")
        return self._tracker.observation()


def replay_images(document, base_dir, *, score_profile=None):
    """Reproduz imagens de um manifesto com procedência e calibração explícitas."""
    from PIL import Image
    if not document.get("source") or not document.get("initial_body_basis") or not document["frames"]:
        raise ValueError("Declare origem, base da calibracao e frames.")
    board = Board(document["width"], document["height"])
    tracker = TemporalVision(board, document["rect"],
                             document.get("max_capture_gap", .20),
                             document.get("max_pending_seconds", .35), score_profile=score_profile)
    events = []
    for index, record in enumerate(document["frames"]):
        event = {"image": record["image"], "timestamp": record["timestamp"]}
        try:
            with Image.open(Path(base_dir)/record["image"]) as capture:
                rgb = np.asarray(capture.convert("RGB"))
            kwargs = {"timestamp": record["timestamp"],
                      "score": None if score_profile is not None else record["score"],
                      "clear": record.get("clear", True)}
            if index == 0:
                result = tracker.initialize(rgb, **kwargs, ordered_body=document["initial_body"],
                                            idle_steps=document["initial_idle_steps"])
            else:
                result = tracker.observe(rgb, **kwargs)
            event.update(result)
        except (ValueError, TypeError, OSError) as error:
            event.update(status="blocked", error=str(error), observation_available=False,
                         decision_due=False, ready_for_online_control=False)
            events.append(event)
            break
        events.append(event)
    return {"schema_version": 1, "mode": "calibrated_image_replay_no_keyboard",
            "source": document["source"], "initial_body_basis": document["initial_body_basis"],
            "score_source": "same_image_pixels" if score_profile is not None else "supplied",
            "timing_basis": document.get("timing_basis", "timestamps supplied by caller"),
            "board": {"width": board.width, "height": board.height}, "rect": document["rect"],
            "input_frames": len(document["frames"]), "processed_frames": len(events),
            "blocked": events[-1]["status"] == "blocked", "events": events}


def main():
    """Salva um relatório novo de reprodução temporal; não carrega nem treina redes."""
    parser = argparse.ArgumentParser(description="Reproduzir capturas com calibracao temporal")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--score-profile", type=Path)
    args = parser.parse_args()
    document = json.loads(args.manifest.read_text(encoding="utf-8"))
    profile = (json.loads(args.score_profile.read_text(encoding="utf-8"))
               if args.score_profile else None)
    report = replay_images(document, args.manifest.parent, score_profile=profile)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2))
    return 2 if report["blocked"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
