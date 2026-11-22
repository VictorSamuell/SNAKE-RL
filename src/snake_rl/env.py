"""Traduz o simulador para a interface usada pelo Gymnasium e pelo DQN.

O simulador continua responsável pelas regras. Este adaptador transforma seu
estado em números e expõe reset()/step() no formato esperado pela biblioteca.
"""

import gymnasium as gym
from gymnasium import spaces
import numpy as np

from snake_rl.core import SnakeGame
from snake_rl.boards import Board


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
        board = np.zeros((3, g.height, g.width), dtype=np.float32)
        # Plano 0: cauda recebe 1/área, o próximo segmento 2/área, e assim por
        # diante. Isso distingue a ordem do corpo, não apenas casas ocupadas.
        for rank, (x, y) in enumerate(reversed(g.snake), start=1):
            board[0, y, x] = rank / g.board.area
        # Planos 1 e 2: indicadores separados para cabeça e comida.
        x, y = g.snake[0]
        board[1, y, x] = 1
        if g.food is not None:
            x, y = g.food
            board[2, y, x] = 1
        extra = np.zeros(5, dtype=np.float32)
        # Direção em one-hot: só a posição correspondente à direção atual vale 1.
        extra[g.direction] = 1
        # Incluir o relógio evita esconder da rede a proximidade da interrupção.
        extra[4] = g.idle_steps / g.max_idle_steps
        return np.concatenate((board.ravel(), extra))  # Vetor para a MLP do DQN.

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
