"""Gymnasium adapter with full body order and an observable idle clock."""

import gymnasium as gym
from gymnasium import spaces
import numpy as np

from snake_rl.core import SnakeGame


class SnakeEnv(gym.Env):
    metadata = {"render_modes": ["ansi"], "render_fps": 12}

    def __init__(self, size: int = 8, render_mode: str | None = None):
        super().__init__()
        if render_mode not in (None, "ansi"):
            raise ValueError("render_mode deve ser None ou ansi.")
        self.game = SnakeGame(size)
        self.render_mode = render_mode
        self.action_space = spaces.Discrete(3)
        self.observation_space = spaces.Box(
            0.0, 1.0, shape=(3 * size * size + 5,), dtype=np.float32
        )

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.game.reset(seed=int(self.np_random.integers(0, 2**32)))
        return self._observation(), self._info()

    def step(self, action):
        if not self.action_space.contains(action):
            raise ValueError(f"Acao invalida: {action!r}")
        result = self.game.step(int(action))
        return (self._observation(), result.reward, result.terminated,
                result.truncated, self._info())

    def _info(self):
        g = self.game
        return {"score": g.score, "length": len(g.snake), "steps": g.steps,
                "is_success": g.reason == "win", "reason": g.reason,
                "occupancy": len(g.snake) / g.size**2}

    def _observation(self):
        g = self.game
        board = np.zeros((3, g.size, g.size), dtype=np.float32)
        for rank, (x, y) in enumerate(reversed(g.snake), start=1):
            board[0, y, x] = rank / g.size**2
        x, y = g.snake[0]
        board[1, y, x] = 1
        if g.food is not None:
            x, y = g.food
            board[2, y, x] = 1
        extra = np.zeros(5, dtype=np.float32)
        extra[g.direction] = 1
        extra[4] = g.idle_steps / g.max_idle_steps
        return np.concatenate((board.ravel(), extra))

    def render(self):
        if self.render_mode != "ansi":
            return None
        g = self.game
        cells = [["." for _ in range(g.size)] for _ in range(g.size)]
        for x, y in g.snake:
            cells[y][x] = "o"
        x, y = g.snake[0]
        cells[y][x] = "H"
        if g.food is not None:
            x, y = g.food
            cells[y][x] = "*"
        return "\n".join(" ".join(row) for row in cells)
