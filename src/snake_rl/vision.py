"""Detector experimental por pixels para a aparência azul padrão do Google Snake.

O par de olhos fornece um candidato à cabeça, independentemente do rastreador.
Pixels parciais nunca são completados com o corpo que o rastreador esperava ver.
Os limiares são heurísticos: aceitação visual não prova sincronização com o jogo.
"""

import argparse
from dataclasses import dataclass
from itertools import combinations
import json
import math
from pathlib import Path

import numpy as np

from snake_rl.boards import Board, PRESETS
from snake_rl.google_adapter import inspect_arena
from snake_rl.tracking import Frame, SnakeTracker, TrackingLost


def _components(mask, *, max_pixels=None):
    """Une faixas horizontais por quatro vizinhos, sem visitar cada pixel em Python.

    Um corpo escuro grande pode parecer parte da máscara das narinas. Faixas
    sobrepostas em linhas adjacentes pertencem à mesma região; contato diagonal
    não conecta. O limite de área descarta regiões inteiras, sem recortá-las.
    """
    edges = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    rows, starts = np.nonzero(edges == 1)
    _, ends = np.nonzero(edges == -1)
    runs = list(zip(rows.tolist(), starts.tolist(), ends.tolist()))
    parents = list(range(len(runs)))

    def root(index):
        """Comprime caminhos para unir faixas já conectadas por outra linha."""
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    previous, current, last_row, cursor = [], [], -2, 0
    for index, (row, left, right) in enumerate(runs):
        if row != last_row:
            previous = current if row == last_row+1 else []
            current, last_row, cursor = [], row, 0
        while cursor < len(previous) and runs[previous[cursor]][2] <= left:
            cursor += 1
        neighbor = cursor
        while neighbor < len(previous) and runs[previous[neighbor]][1] < right:
            parents[root(index)] = root(previous[neighbor])
            neighbor += 1
        current.append(index)
    groups = {}
    for index, run in enumerate(runs):
        groups.setdefault(root(index), []).append(run)
    for group in groups.values():
        area = sum(right-left for _, left, right in group)
        if max_pixels is not None and area > max_pixels:
            continue
        # Só materializa coordenadas das regiões que o detector pode aceitar.
        yield np.concatenate([np.column_stack((np.full(right-left, row), np.arange(left, right)))
                              for row, left, right in group])


def _eye_pairs(arena, cell_width, cell_height):
    """Localiza olhos e estima orientação pelo pescoço, nunca pelo olhar.

    No Google, as pupilas olham para a fruta mesmo quando a cobra anda para
    outro lado. O eixo do par e o azul atrás da cabeça dão uma hipótese de
    direção; azul dos dois lados deixa essa hipótese explicitamente ambígua.
    """
    red, green, blue = arena[..., 0], arena[..., 1], arena[..., 2]
    white = (red > 210) & (green > 210) & (blue > 210)
    snake = (blue > 140) & (blue > red * 1.3) & (blue > green * 1.2)
    cell = min(cell_width, cell_height)
    eyes = []
    for points in _components(white, max_pixels=.12 * cell**2):
        if not .025 * cell**2 <= len(points) <= .12 * cell**2:
            continue
        top, left = points.min(axis=0)
        bottom, right = points.max(axis=0) + 1
        margin = max(1, round(.15 * cell))
        surround = snake[max(0, top-margin):bottom+margin, max(0, left-margin):right+margin]
        if surround.mean() < .20:
            continue
        cy, cx = points.mean(axis=0)
        eyes.append((float(cx), float(cy), len(points)))
    pairs = []
    for a, b in combinations(eyes, 2):
        dx, dy = abs(a[0]-b[0]), abs(a[1]-b[1])
        if not .65 <= a[2] / b[2] <= 1.55:
            continue
        # Olhos empilhados indicam direção horizontal; lado a lado, vertical.
        if dx < .15*cell and .4*cell < dy < .8*cell:
            horizontal = True
            positive, negative = 1, 3
        elif dy < .15*cell and .4*cell < dx < .8*cell:
            horizontal = False
            positive, negative = 2, 0
        else:
            continue
        cx, cy = (a[0]+b[0])/2, (a[1]+b[1])/2
        support = []
        for sign in (-1, 1):
            # A região é retangular: recortar diretamente evita criar vários
            # mapas do tamanho da arena a cada frame, mantendo os mesmos pixels.
            low, high = sorted((sign*.65*cell, sign*1.65*cell))
            x0, x1 = (cx+low, cx+high) if horizontal else (cx-.30*cell, cx+.30*cell)
            y0, y1 = (cy-.30*cell, cy+.30*cell) if horizontal else (cy+low, cy+high)
            left, right = max(0, math.ceil(x0)), min(snake.shape[1], math.floor(x1)+1)
            top, bottom = max(0, math.ceil(y0)), min(snake.shape[0], math.floor(y1)+1)
            region = snake[top:bottom, left:right] if left < right and top < bottom else None
            support.append(float(region.mean()) if region is not None and region.size else 0.0)
        direction = None
        if max(support) > .30 and abs(support[0]-support[1]) > .20:
            direction = positive if support[0] > support[1] else negative
        pairs.append({"center_cells": [cx/cell_width, cy/cell_height],
                      "direction_candidate": direction,
                      "movement_axis": "horizontal" if horizontal else "vertical",
                      "direction_basis": "neck_blue_support",
                      "neck_support_negative_positive": support})
    return sorted(pairs, key=lambda pair: pair["center_cells"])


def _pixel_nose_pairs(arena, cell_width, cell_height):
    """Localiza as duas narinas quadradas da aparência pixel durante piscadas.

    Não usa esta geometria em outras aparências. Pupilas são mais alongadas;
    tamanho, proporção, separação e azul ao redor filtram essas falsas marcas.
    O sentido do movimento continua vindo do histórico validado pelo piloto.
    """
    red, green, blue = arena[..., 0], arena[..., 1], arena[..., 2]
    dark = (red < 65) & (green < 115) & (blue > 90) & (blue < 210) & (blue > 1.4*green)
    snake = (blue > 140) & (blue > red*1.3) & (blue > green*1.2)
    cell = min(cell_width, cell_height)
    marks = []
    for points in _components(dark, max_pixels=.016*cell**2):
        top, left = points.min(axis=0)
        bottom, right = points.max(axis=0)+1
        width, height = right-left, bottom-top
        if not .004*cell**2 <= len(points) <= .016*cell**2 or min(width, height)/max(width, height) < .65:
            continue
        margin = max(1, round(.08*cell))
        region = snake[max(0, top-margin):bottom+margin, max(0, left-margin):right+margin]
        if region.mean() < .65:
            continue
        cy, cx = points.mean(axis=0)
        marks.append((float(cx), float(cy), len(points)))
    pairs = []
    for a, b in combinations(marks, 2):
        dx, dy = abs(a[0]-b[0]), abs(a[1]-b[1])
        if not .5 <= a[2]/b[2] <= 2:
            continue
        axis = ("horizontal" if dx < .12*cell and .55*cell < dy < .78*cell else
                "vertical" if dy < .12*cell and .55*cell < dx < .78*cell else None)
        if axis:
            pairs.append({"center_cells": [(a[0]+b[0])/2/cell_width, (a[1]+b[1])/2/cell_height],
                          "movement_axis": axis, "direction_candidate": None,
                          "marker": "pixel_nose"})
    return pairs


@dataclass(frozen=True)
class VisualDetection:
    """Mantém diagnósticos auditáveis mesmo quando nenhum Frame pode ser emitido."""

    frame: Frame | None
    report: dict


def detect_frame(rgb, rect, board: Board, *, timestamp, score, clear=True):
    """Lê pixels e aceita só células bem definidas; placar e tempo vêm do chamador.

    Não há OCR do placar, detecção universal de menus ou reconhecimento de skins.
    clear=False deve ser informado quando o transporte observar uma sobreposição.
    A relação comprimento=placar+3 é uma hipótese explícita deste adaptador.
    """
    inspection = inspect_arena(rgb, rect, board)
    x, y, width, height = rect
    arena = rgb[y:y+height, x:x+width].astype(np.int16)
    pairs = _eye_pairs(arena, width/board.width, height/board.height)
    occupied = [(c["x"], c["y"]) for c in inspection["cells"] if c["snake_fraction"] >= .55]
    partial = [(c["x"], c["y"]) for c in inspection["cells"] if .08 < c["snake_fraction"] < .55]
    reasons = []
    if not clear:
        reasons.append("occluded_frame")
    if not np.isfinite(timestamp) or type(score) is not int or score < 0:
        reasons.append("invalid_clock_or_score")
    head = None
    if len(pairs) != 1:
        reasons.append("missing_or_multiple_eye_pairs")
    else:
        center = pairs[0]["center_cells"]
        if pairs[0]["direction_candidate"] is None:
            reasons.append("ambiguous_body_direction")
        head = tuple(int(v) for v in center)
        if any(abs(v % 1 - .5) > .10 for v in center):
            reasons.append("head_between_cells")
        if head not in occupied:
            reasons.append("head_without_solid_body_cell")
    if partial:
        reasons.append("partial_body_cells")
    if type(score) is int and len(occupied) != score + 3:
        reasons.append("body_length_score_mismatch")
    food_cells = inspection["food_candidates"]
    full = len(occupied) == board.area
    if len(food_cells) != (0 if full else 1):
        reasons.append("missing_or_multiple_food_cells")
    food = tuple(food_cells[0]) if len(food_cells) == 1 else None
    if food in occupied:
        reasons.append("food_overlaps_body")
    frame = None if reasons else Frame(timestamp, head, frozenset(occupied), food, score)
    report = {"schema_version": 1, "mode": "experimental_pixels_no_keyboard",
              "board": {"width": board.width, "height": board.height, "preset": board.preset},
              "arena_pixels": list(rect), "timestamp": timestamp, "score_supplied": score,
              "initial_length_assumption": 3, "accepted": frame is not None,
              "ready_for_dqn": False, "reasons": reasons, "eye_pairs": pairs,
              "head_candidate": head, "occupied_candidates": occupied,
              "partial_cells": partial, "food_candidates": food_cells}
    return VisualDetection(frame, report)


class VisualTracker:
    """Liga pixels ao rastreador; recusa visual invalida o estado anteriormente aceito."""

    def __init__(self, board, rect, max_gap_seconds=.20):
        """Fixa a calibração e mantém o mesmo contrato temporal do SnakeTracker."""
        self.board, self.rect = board, rect
        self.tracker = SnakeTracker(board, max_gap_seconds)

    def observe(self, rgb, *, timestamp, score, clear=True, initial_body=None, idle_steps=0):
        """Inicializa explicitamente ou atualiza; nunca envia teclas nem chama uma rede."""
        try:
            detection = detect_frame(rgb, self.rect, self.board, timestamp=timestamp,
                                     score=score, clear=clear)
            if detection.frame is None:
                self.tracker.invalidate("visual_detection_rejected")
                return {**detection.report, "tracking_status": "blocked"}
            if initial_body is not None:
                self.tracker.initialize(detection.frame, initial_body, idle_steps)
                moved = False
            else:
                moved = self.tracker.update(detection.frame)
            if detection.report["eye_pairs"][0]["direction_candidate"] != self.tracker.direction:
                raise TrackingLost("eye_direction_disagrees_with_body")
            return {**detection.report, "tracking_status": self.tracker.reason,
                    "moved": moved, "observation_available": True}
        except (ValueError, TypeError):
            # Inclusive falhas na calibração devem revogar uma observação antiga.
            self.tracker.invalidate("visual_or_tracking_error")
            raise


def main():
    """Gera um diagnóstico novo de uma captura, sem confundi-lo com controle online."""
    parser = argparse.ArgumentParser(description="Deteccao experimental por pixels (sem teclado)")
    parser.add_argument("image", type=Path)
    parser.add_argument("--rect", nargs=4, type=int, required=True)
    parser.add_argument("--preset", choices=PRESETS, default="google-normal")
    parser.add_argument("--score", type=int, required=True)
    parser.add_argument("--timestamp", type=float, default=0.0)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not np.isfinite(args.timestamp) or args.score < 0:
        parser.error("timestamp deve ser finito e score deve ser nao negativo")
    from PIL import Image
    with Image.open(args.image) as capture:
        result = detect_frame(np.asarray(capture.convert("RGB")), args.rect,
                              PRESETS[args.preset], timestamp=args.timestamp, score=args.score)
    report = {"source_image": args.image.as_posix(), **result.report}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2))
    return 0 if result.frame is not None else 2


if __name__ == "__main__":
    raise SystemExit(main())
