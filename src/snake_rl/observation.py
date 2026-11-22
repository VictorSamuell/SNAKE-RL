"""Codificação única para estados do simulador e estados externos já validados."""

import numpy as np

from snake_rl.boards import Board


def encode_observation(board: Board, snake, food, direction: int, idle_steps: int) -> np.ndarray:
    """Preserva o formato usado pelos modelos existentes, sem inferir dados ausentes.

    snake deve estar ordenada da cabeça à cauda. A validação de transições é
    responsabilidade do simulador ou do rastreador antes de chamar esta função.
    """
    planes = np.zeros((3, board.height, board.width), dtype=np.float32)
    # A ordem distingue quando cada segmento poderá liberar sua casa.
    for rank, (x, y) in enumerate(reversed(snake), start=1):
        planes[0, y, x] = rank / board.area
    x, y = snake[0]
    planes[1, y, x] = 1
    if food is not None:
        x, y = food
        planes[2, y, x] = 1
    extra = np.zeros(5, dtype=np.float32)
    extra[direction] = 1
    extra[4] = idle_steps / (4 * board.area)
    return np.concatenate((planes.ravel(), extra))
