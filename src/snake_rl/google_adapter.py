"""Primeira etapa da conexão visual com Google Snake: calibração e teclado.

Analisa somente a arena recortada, na aparência padrão. Uma imagem não fornece
a ordem dos segmentos nem o relógio da partida; não fabricamos esses dados
para alimentar o DQN. Este módulo ainda não é um jogador autônomo no navegador.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from snake_rl.boards import PRESETS, Board
from snake_rl.core import DIRECTIONS, TURNS

KEYS = ("ArrowUp", "ArrowRight", "ArrowDown", "ArrowLeft")


def action_to_key(direction: int, action: int) -> str:
    """Traduz frente/esquerda/direita para uma seta absoluta do navegador."""
    if direction not in range(4) or action not in range(3):
        raise ValueError("Direcao ou acao invalida.")
    return KEYS[(direction + TURNS[action]) % 4]


def direction_from_heads(previous, current) -> int:
    """Aceita apenas um deslocamento observado de uma casa, sem supor saltos."""
    delta = (current[0] - previous[0], current[1] - previous[1])
    if delta not in DIRECTIONS:
        raise ValueError("Movimento ausente ou frames perdidos: ressincronize antes de agir.")
    return DIRECTIONS.index(delta)


def inspect_arena(rgb: np.ndarray, rect, board: Board) -> dict:
    """Mede cores por célula; retorna candidatos, não um estado lógico completo.

    rect contém x, y, largura e altura em pixels da arena, excluindo cabeçalho e
    bordas. Interpolação, olhos e curvas podem dividir a cobra entre células.
    Por isso, conservamos as frações em vez de inferir cabeça e cauda por chute.
    """
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("A captura precisa estar em RGB.")
    x, y, width, height = rect
    if min(x, y) < 0 or min(width, height) <= 0 or x + width > rgb.shape[1] or y + height > rgb.shape[0]:
        raise ValueError("Arena fora dos limites da captura.")
    if abs(width / board.width - height / board.height) > 1:
        raise ValueError("Calibracao inconsistente: as celulas devem ser quadradas.")
    cells = []
    # int16 evita estouro ao comparar canais de cor originalmente uint8.
    for row in range(board.height):
        for col in range(board.width):
            left, right = x + round(col * width / board.width), x + round((col + 1) * width / board.width)
            top, bottom = y + round(row * height / board.height), y + round((row + 1) * height / board.height)
            patch = rgb[top:bottom, left:right].astype(np.int16)
            if patch.size == 0:
                raise ValueError("Resolucao insuficiente para ler as celulas.")
            red, green, blue = patch[..., 0], patch[..., 1], patch[..., 2]
            food = (red > 150) & (red > green * 1.5) & (red > blue * 1.5)
            snake = (blue > 140) & (blue > red * 1.3) & (blue > green * 1.2)
            cells.append({"x": col, "y": row, "food_fraction": round(float(food.mean()), 4),
                          "snake_fraction": round(float(snake.mean()), 4)})
    food_cells = [[c["x"], c["y"]] for c in cells if c["food_fraction"] > .15]
    return {"preset": board.preset, "width": board.width, "height": board.height,
            "arena_pixels": list(rect), "food_candidates": food_cells,
            "single_food_detected": len(food_cells) == 1, "ready_for_dqn": False,
            "missing": ["ordered_body", "head_direction", "temporal_synchronization"],
            "cells": cells}


def main():
    """Analisa uma captura salva; não envia teclas nem modifica o navegador."""
    parser = argparse.ArgumentParser(description="Inspecao visual calibrada do Google Snake")
    parser.add_argument("image", type=Path)
    parser.add_argument("--rect", nargs=4, type=int, required=True, metavar=("X", "Y", "W", "H"))
    parser.add_argument("--preset", choices=PRESETS, default="google-normal")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    from PIL import Image
    with Image.open(args.image) as capture:
        report = inspect_arena(np.asarray(capture.convert("RGB")), args.rect, PRESETS[args.preset])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "cells"}, indent=2))
    print(f"Relatorio: {args.out.resolve()}")


if __name__ == "__main__":
    main()
