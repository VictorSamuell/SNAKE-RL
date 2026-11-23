"""Rastreamento conservador de estados discretos observados no jogo externo.

Este módulo não transforma pixels em fatos. Recebe detecções completas e exige
um corpo inicial ordenado confirmado; qualquer inconsistência bloqueia decisões
até uma inicialização explícita. O relógio local usa passos, nunca segundos.
"""

from dataclasses import dataclass
import math

from snake_rl.boards import Board
from snake_rl.core import DIRECTIONS
from snake_rl.observation import encode_observation


class TrackingLost(ValueError):
    """Indica que não há evidência suficiente para autorizar outra decisão."""


@dataclass(frozen=True)
class Frame:
    """Detecção de um instante, em células, com tempo monotônico em segundos.

    occupied não contém ordem. head precisa vir de uma detecção independente,
    score do placar, e clear=False sinaliza menu, animação ambígua ou oclusão.
    """

    timestamp: float
    head: tuple[int, int]
    occupied: frozenset[tuple[int, int]]
    food: tuple[int, int] | None
    score: int
    clear: bool = True


class SnakeTracker:
    """Reconstrói o corpo por transições validadas, sem inventar quadros perdidos."""

    def __init__(self, board: Board, max_gap_seconds: float = .20):
        """Define o maior intervalo aceitável entre capturas; não calibra o jogo."""
        if not math.isfinite(max_gap_seconds) or max_gap_seconds <= 0:
            raise ValueError("O intervalo maximo precisa ser positivo e finito.")
        self.board = board
        self.max_gap_seconds = max_gap_seconds
        self.synced = False
        self.reason = "not_initialized"
        self.last_frame = None
        self.snake = ()
        self.direction = 0
        self.idle_steps = 0
        self.moves = 0

    def invalidate(self, reason):
        """Revoga o estado quando o detector não consegue entregar um novo Frame."""
        self.synced = False
        self.reason = reason

    def _fail(self, reason):
        """Invalida a autorização de agir, preservando o último estado aceito."""
        self.invalidate(reason)
        raise TrackingLost(reason)

    def _validate_frame(self, frame):
        """Recusa posições impossíveis, placar inválido ou observação obstruída."""
        if not frame.clear:
            self._fail("occluded_or_ambiguous_frame")
        if not math.isfinite(frame.timestamp) or type(frame.score) is not int or frame.score < 0:
            self._fail("invalid_clock_or_score")
        positions = set(frame.occupied) | {frame.head}
        if frame.food is not None:
            positions.add(frame.food)
        for position in positions:
            if (len(position) != 2 or any(type(v) is not int for v in position)
                    or not 0 <= position[0] < self.board.width
                    or not 0 <= position[1] < self.board.height):
                self._fail("position_outside_board")
        if len(frame.occupied) < 3 or frame.head not in frame.occupied:
            self._fail("invalid_occupied_cells")
        if frame.food in frame.occupied:
            self._fail("food_overlaps_body")
        if (frame.food is None) != (len(frame.occupied) == self.board.area):
            self._fail("missing_food_or_invalid_full_board")

    def initialize(self, frame: Frame, ordered_body, idle_steps: int = 0):
        """Aceita uma configuração confirmada, inclusive o tempo sem comer conhecido.

        O caminho usual começa no início da partida com idle_steps=0. Inicializar
        no meio exige medir esse contador; não o deduzimos de uma captura isolada.
        """
        self.synced = False
        self._validate_frame(frame)
        body = tuple(tuple(point) for point in ordered_body)
        if (len(body) != len(frame.occupied) or set(body) != set(frame.occupied)
                or not body or body[0] != frame.head):
            self._fail("initial_body_does_not_match_frame")
        for a, b in zip(body, body[1:]):
            if (a[0] - b[0], a[1] - b[1]) not in DIRECTIONS:
                self._fail("initial_body_not_connected")
        if type(idle_steps) is not int or not 0 <= idle_steps < 4 * self.board.area:
            self._fail("invalid_idle_clock")
        self.snake = body
        head, neck = body[:2]
        self.direction = DIRECTIONS.index((head[0] - neck[0], head[1] - neck[1]))
        self.idle_steps, self.moves = idle_steps, 0
        self.last_frame = frame
        self.synced, self.reason = True, "initialized"

    def update(self, frame: Frame) -> bool:
        """Retorna True somente quando um movimento completo novo foi confirmado.

        Capturas idênticas atualizam o relógio de captura, mas não contam passos
        nem autorizam uma segunda ação. Crescimento deve coincidir com a comida
        anterior e incremento de exatamente um no placar.
        """
        if not self.synced:
            self._fail("explicit_reinitialization_required")
        self._validate_frame(frame)
        old = self.last_frame
        elapsed = frame.timestamp - old.timestamp
        if elapsed <= 0 or elapsed > self.max_gap_seconds:
            self._fail("invalid_capture_interval")
        if (frame.head, frame.occupied, frame.food, frame.score) == (
                old.head, old.occupied, old.food, old.score):
            self.last_frame = frame
            self.reason = "duplicate_frame"
            return False
        delta = (frame.head[0] - old.head[0], frame.head[1] - old.head[1])
        if delta not in DIRECTIONS:
            self._fail("missing_or_multiple_moves")
        direction = DIRECTIONS.index(delta)
        if (direction - self.direction) % 4 == 2:
            self._fail("illegal_reverse")
        growing = frame.head == old.food
        predicted = (frame.head,) + (self.snake if growing else self.snake[:-1])
        if len(set(predicted)) != len(predicted) or set(predicted) != set(frame.occupied):
            self._fail("body_transition_mismatch")
        if frame.score != old.score + int(growing):
            self._fail("score_growth_mismatch")
        if not growing and frame.food != old.food:
            self._fail("food_changed_without_growth")
        idle = 0 if growing else self.idle_steps + 1
        if idle >= 4 * self.board.area:
            self._fail("simulator_idle_limit_reached")
        # Só publica o novo estado depois de todas as verificações.
        self.snake, self.direction = predicted, direction
        self.idle_steps = idle
        self.moves += 1
        self.last_frame = frame
        self.reason = "move_confirmed"
        return True

    def observation(self):
        """Entrega a mesma codificação do treino, apenas enquanto sincronizado."""
        if not self.synced:
            raise TrackingLost("observation_blocked_until_reinitialization")
        return encode_observation(self.board, self.snake, self.last_frame.food,
                                  self.direction, self.idle_steps)

    @property
    def won(self):
        """Reconhece tabuleiro completo sem solicitar nova ação após a vitória."""
        return self.synced and len(self.snake) == self.board.area
