"""Traduz o simulador para a interface usada pelo Gymnasium e pelo DQN.

O simulador continua responsável pelas regras. Este adaptador transforma seu
estado em números e expõe reset()/step() no formato esperado pela biblioteca.
"""

import gymnasium as gym
from gymnasium import spaces
import numpy as np

from snake_rl.core import SnakeGame
from snake_rl.boards import Board
from snake_rl.observation import encode_observation


class SnakeEnv(gym.Env):
    """Ambiente com três ações e observação que inclui a ordem inteira do corpo."""
    metadata = {"render_modes": ["ansi"], "render_fps": 12}

    def __init__(self, size: int = 8, render_mode: str | None = None, *, board: Board | None = None):
        """Declara previamente os formatos de ações e observações aceitos."""
        super().__init__()
        if render_mode not in (None, "ansi"):
            raise ValueError("render_mode deve ser None ou ansi.")
        self.game = SnakeGame(size, board=board)
        self.render_mode = render_mode
        self.action_space = spaces.Discrete(3)
        # Três mapas com largura × altura casas + direções + contador normalizado.
        # Todos os valores ficam entre 0 e 1; float32 é o formato usado pela rede.
        self.observation_space = spaces.Box(
            0.0, 1.0, shape=(3 * self.game.board.area + 5,), dtype=np.float32
        )

    def reset(self, *, seed=None, options=None):
        """Inicia um episódio e devolve (observação, informações de avaliação)."""
        super().reset(seed=seed)
        # Derivar a seed do gerador do Gymnasium mantém seu contrato de reset.
        # Uma mesma seed reproduz o jogo, sem alterar o RNG global do Python.
        self.game.reset(seed=int(self.np_random.integers(0, 2**32)))
        return self._observation(), self._info()

    def step(self, action):
        """Devolve (estado, recompensa, terminated, truncated, informações)."""
        if not self.action_space.contains(action):
            raise ValueError(f"Acao invalida: {action!r}")
        result = self.game.step(int(action))
        return (self._observation(), result.reward, result.terminated,
                result.truncated, self._info())

    def _info(self):
        """Expõe métricas para logs; este dicionário não é a entrada da rede."""
        g = self.game
        return {"score": g.score, "length": len(g.snake), "steps": g.steps,
                "is_success": g.reason == "win", "reason": g.reason,
                "occupancy": len(g.snake) / g.board.area}

    def _observation(self):
        """Codifica corpo, cabeça, fruta, direção e tempo sem comer num vetor."""
        g = self.game
        return encode_observation(g.board, g.snake, g.food, g.direction, g.idle_steps)

    def render(self):
        """Produz texto para inspeção; a janela gráfica fica em viewer.py."""
        if self.render_mode != "ansi":
            return None
        g = self.game
        cells = [["." for _ in range(g.width)] for _ in range(g.height)]
        for x, y in g.snake:
            cells[y][x] = "o"
        x, y = g.snake[0]
        cells[y][x] = "H"
        if g.food is not None:
            x, y = g.food
            cells[y][x] = "*"
        return "\n".join(" ".join(row) for row in cells)
