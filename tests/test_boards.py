"""Regressões para retângulos, presets do Google e tabuleiros ímpar × ímpar."""

import unittest

from stable_baselines3.common.env_checker import check_env

from snake_rl.boards import Board, PRESETS, resolve_board
from snake_rl.cli import evaluate
from snake_rl.core import CycleAgent, DIRECTIONS, SnakeGame, hamiltonian_cycle
from snake_rl.env import SnakeEnv


class BoardTests(unittest.TestCase):
    """Confere cobertura dos percursos e preserva as regras em geometrias novas."""

    def test_google_presets_and_max_scores(self):
        """Os presets usam colunas × linhas e três segmentos iniciais."""
        for name, width, height, apples in (
            ("google-small", 10, 9, 87), ("google-normal", 17, 15, 252),
            ("google-large", 24, 21, 501),
        ):
            with self.subTest(preset=name):
                board = resolve_board(preset=name)
                game = SnakeGame(board=board)
                self.assertEqual((game.width, game.height), (width, height))
                self.assertEqual(board.area - len(game.snake), apples)

    def test_cycles_cover_rectangles_with_adjacent_closed_edges(self):
        """Cada casa aparece uma vez, inclusive quando é preciso transpor o ciclo."""
        for board in (Board(10, 9), Board(9, 10), Board(24, 21), Board(4, 4)):
            with self.subTest(board=board):
                cycle = hamiltonian_cycle(board=board)
                self.assertEqual(len(cycle), board.area)
                self.assertEqual(set(cycle), {(x, y) for y in range(board.height)
                                             for x in range(board.width)})
                for a, b in zip(cycle, cycle[1:] + cycle[:1]):
                    self.assertEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 1)

    def test_rectangular_cycle_agents_really_fill_the_board(self):
        """Exercita crescimento até o final, além de verificar o desenho do ciclo."""
        for board in (Board(10, 9), Board(9, 10), Board(24, 21)):
            with self.subTest(board=board):
                game, agent = SnakeGame(board=board), CycleAgent(board=board)
                game.reset(42)
                for _ in range(board.area**2):
                    result = game.step(agent.act(game))
                    if result.terminated or result.truncated:
                        break
                self.assertEqual(game.reason, "win")
                self.assertEqual(game.score, board.area - 3)

    def test_odd_board_supports_game_but_rejects_cycle(self):
        """A limitação matemática pertence ao jogador, não às regras do jogo."""
        board = PRESETS["google-normal"]
        env = SnakeEnv(board=board)
        obs, _ = env.reset(seed=10000)
        self.assertTrue(env.observation_space.contains(obs))
        with self.assertRaisesRegex(ValueError, "dois lados impares"):
            CycleAgent(board=board)
        result = env.step(0)
        self.assertFalse(result[2])

    def test_odd_board_can_still_finish_along_a_path(self):
        """Ausência de ciclo não impede uma vitória ao consumir a última casa."""
        board = PRESETS["google-normal"]
        game = SnakeGame(board=board)
        # Caminho aberto em zigue-zague: não tenta fechar um ciclo impossível.
        path = [(x, y) for y in range(board.height)
                for x in (range(board.width) if y % 2 == 0
                          else range(board.width - 1, -1, -1))]
        game.snake, game.food = list(reversed(path[:-1])), path[-1]
        game.score = len(game.snake) - 3
        head, neck = game.snake[:2]
        game.direction = DIRECTIONS.index((head[0] - neck[0], head[1] - neck[1]))
        self.assertEqual(game.step(0).reason, "win")
        self.assertEqual((len(game.snake), game.score), (255, 252))

    def test_rectangle_checks_width_and_height_separately(self):
        """A borda horizontal não pode usar a altura, nem a vertical usar a largura."""
        game = SnakeGame(board=Board(10, 9))
        game.snake, game.direction = [(9, 3), (8, 3), (7, 3)], 1
        game.food = (0, 0)
        self.assertEqual(game.step(0).reason, "wall")
        game.reset(42)
        game.snake, game.direction = [(3, 8), (3, 7), (3, 6)], 2
        game.food = (0, 0)
        self.assertEqual(game.step(0).reason, "wall")

    def test_all_presets_meet_gym_contract(self):
        """A observação retangular tem três planos completos e cinco extras."""
        for board in PRESETS.values():
            with self.subTest(board=board):
                env = SnakeEnv(board=board, render_mode="ansi")
                check_env(env)
                obs, _ = env.reset(seed=42)
                self.assertEqual(obs.shape, (3 * board.area + 5,))
                rows = env.render().splitlines()
                self.assertEqual(len(rows), board.height)
                self.assertTrue(all(len(row.split()) == board.width for row in rows))

    def test_original_screenshot_remains_reproducible(self):
        """O 8×8 da imagem enviada continua vencendo em 977 movimentos na seed 10000."""
        report = evaluate("cycle", size=8, episodes=1, seed=10000)
        self.assertEqual((report["wins"], report["mean_score"], report["mean_steps"]),
                         (1, 61, 977))

    def test_board_selection_rejects_ambiguous_or_invalid_inputs(self):
        """Não ignora silenciosamente dimensões inválidas ou duas seleções juntas."""
        with self.assertRaises(ValueError):
            resolve_board(size=8, preset="google-small")
        with self.assertRaises(ValueError):
            Board(3, 8)
        with self.assertRaises(ValueError):
            resolve_board(preset="nao-existe")


if __name__ == "__main__":
    unittest.main()
