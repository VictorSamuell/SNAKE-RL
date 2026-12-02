"""Verifica vitórias, ordem circular e métricas dos atalhos no simulador real."""

import unittest

from snake_rl.boards import Board
from snake_rl.core import SnakeGame, ShortcutCycleAgent
from snake_rl.cli import evaluate


class ShortcutTests(unittest.TestCase):
    """Exercita trajetórias completas, incluindo crescimento perto da cauda."""

    def test_full_games_preserve_order_and_fill_board(self):
        """Cada segmento permanece na ordem circular após todos os atalhos."""
        for board, seeds in ((Board(4, 4), 20), (Board(8, 8), 10),
                             (Board(10, 9), 10), (Board(9, 10), 10), (Board(24, 21), 2)):
            for seed in range(seeds):
                game, agent = SnakeGame(board=board), ShortcutCycleAgent(board=board)
                game.reset(seed)
                while not game.done:
                    game.step(agent.act(game))
                    ids = [agent.indices[p] for p in reversed(game.snake)]
                    span = sum((b-a) % board.area for a, b in zip(ids, ids[1:]))
                    self.assertLess(span, board.area)
                self.assertEqual(game.reason, "win", (board, seed, game.score))
                self.assertEqual(game.score, board.area-3)

    def test_benchmark_reproducible_and_faster_than_cycle_on_fixed_seeds(self):
        """Compara médias sem alegar que todo sorteio individual será mais rápido."""
        shortcuts = evaluate("shortcut", 8, 20, 10000)
        self.assertEqual(shortcuts, evaluate("shortcut", 8, 20, 10000))
        cycle = evaluate("cycle", 8, 20, 10000)
        self.assertEqual(shortcuts["wins"], 20)
        self.assertLess(shortcuts["mean_steps"], cycle["mean_steps"])

    def test_odd_board_and_disordered_body_are_rejected(self):
        """Não aplica a garantia do ciclo a uma geometria ou ordem incompatível."""
        with self.assertRaises(ValueError):
            ShortcutCycleAgent(board=Board(5, 5))
        game, agent = SnakeGame(4), ShortcutCycleAgent(4)
        game.snake = [(0, 0), (0, 1), (1, 1), (1, 0)]
        with self.assertRaises(ValueError):
            agent.act(game)


if __name__ == "__main__":
    unittest.main()
