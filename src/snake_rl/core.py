"""Deterministic, graphics-free game rules. Coordinates are (x, y)."""

from dataclasses import dataclass
import random

DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))
TURNS = (0, -1, 1)  # straight, left, right


@dataclass(frozen=True)
class Transition:
    reward: float
    terminated: bool
    truncated: bool
    reason: str


def hamiltonian_cycle(size: int) -> list[tuple[int, int]]:
    """Cycle for an even square, starting at the top-left and moving down."""
    if size < 4 or size % 2:
        raise ValueError("Use um tamanho par maior ou igual a 4.")
    cycle = [(0, 0)]
    for x in range(size):
        rows = range(1, size) if x % 2 == 0 else range(size - 1, 0, -1)
        cycle.extend((x, y) for y in rows)
    cycle.extend((x, 0) for x in range(size - 1, 0, -1))
    return cycle


class SnakeGame:
    def __init__(self, size: int = 8):
        hamiltonian_cycle(size)  # validate supported boards
        self.size = size
        self.max_idle_steps = 4 * size * size
        self.rng = random.Random()
        self.reset()

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.rng.seed(seed)
        self.snake = [(0, 2), (0, 1), (0, 0)]  # head first
        self.direction = 2
        self.score = self.steps = self.idle_steps = 0
        self.done = False
        self.reason = "playing"
        self._spawn_food()

    def _spawn_food(self) -> None:
        occupied = set(self.snake)
        free = [(x, y) for y in range(self.size) for x in range(self.size)
                if (x, y) not in occupied]
        self.food = self.rng.choice(free) if free else None

    def step(self, action: int) -> Transition:
        if self.done:
            raise RuntimeError("A partida terminou. Chame reset().")
        if action not in (0, 1, 2):
            raise ValueError("Acao deve ser 0 (frente), 1 (esquerda) ou 2 (direita).")
        self.direction = (self.direction + TURNS[action]) % 4
        dx, dy = DIRECTIONS[self.direction]
        x, y = self.snake[0]
        head = (x + dx, y + dy)
        growing = head == self.food
        # Entering the current tail cell is legal when the tail moves away.
        occupied = self.snake if growing else self.snake[:-1]
        self.steps += 1
        if not (0 <= head[0] < self.size and 0 <= head[1] < self.size):
            return self._finish(-1.0, "wall")
        if head in occupied:
            return self._finish(-1.0, "body")
        self.snake.insert(0, head)
        if growing:
            self.score += 1
            self.idle_steps = 0
            self._spawn_food()
            if self.food is None:
                return self._finish(10.0, "win")
            return Transition(1.0, False, False, "food")
        self.snake.pop()
        self.idle_steps += 1
        if self.idle_steps >= self.max_idle_steps:
            self.done = True
            self.reason = "timeout"
            return Transition(0.0, False, True, "timeout")
        return Transition(0.0, False, False, "playing")

    def _finish(self, reward: float, reason: str) -> Transition:
        self.done, self.reason = True, reason
        return Transition(reward, True, False, reason)


class CycleAgent:
    """Programmed reference, not a learned model. Use from a fresh reset."""
    def __init__(self, size: int):
        cycle = hamiltonian_cycle(size)
        self.successors = dict(zip(cycle, cycle[1:] + cycle[:1]))

    def act(self, game: SnakeGame) -> int:
        head = game.snake[0]
        target = self.successors[head]
        delta = (target[0] - head[0], target[1] - head[1])
        direction = DIRECTIONS.index(delta)
        turn = (direction - game.direction) % 4
        if turn == 2:
            raise ValueError("A cobra nao esta alinhada ao ciclo de referencia.")
        return {0: 0, 3: 1, 1: 2}[turn]
