"""Valida rastreamento contra partidas completas, incluindo falhas de percepção."""

from dataclasses import replace
import unittest
import numpy as np

from snake_rl.boards import Board
from snake_rl.core import CycleAgent
from snake_rl.env import SnakeEnv
from snake_rl.tracking import Frame, SnakeTracker, TrackingLost


def frame_from_game(game, timestamp):
    """Produz uma detecção perfeita de teste; não representa reconhecimento de imagem."""
    return Frame(timestamp, game.snake[0], frozenset(game.snake), game.food, game.score)


class TrackingTests(unittest.TestCase):
    """Compara a reconstrução externa com a verdade conhecida do simulador."""

    def setUp(self):
        """Prepara uma partida pequena com a maçã imediatamente à frente."""
        self.env = SnakeEnv(4)
        self.env.reset(seed=42)
        self.env.game.food = (0, 3)
        self.first = frame_from_game(self.env.game, 0.)
        self.tracker = SnakeTracker(Board(4, 4))
        self.tracker.initialize(self.first, self.env.game.snake)

    def test_full_games_match_training_observations(self):
        """Corpo e vetor devem coincidir em cada passo, do início à vitória."""
        for board in (Board(4, 4), Board(6, 4), Board(5, 4)):
            for seed in range(3):
                with self.subTest(board=board, seed=seed):
                    env = SnakeEnv(board=board)
                    expected, _ = env.reset(seed=seed)
                    tracker = SnakeTracker(board)
                    tracker.initialize(frame_from_game(env.game, 0.), env.game.snake)
                    np.testing.assert_array_equal(tracker.observation(), expected)
                    agent = CycleAgent(board=board)
                    for step in range(1, board.area**2 + 1):
                        expected, _, done, truncated, _ = env.step(agent.act(env.game))
                        self.assertTrue(tracker.update(frame_from_game(env.game, step * .1)))
                        self.assertEqual(tracker.snake, tuple(env.game.snake))
                        np.testing.assert_array_equal(tracker.observation(), expected)
                        if done or truncated:
                            break
                    self.assertTrue(tracker.won)

    def test_duplicate_does_not_count_move(self):
        """Captura repetida não aumenta tempo sem comida nem pede outra ação."""
        self.assertFalse(self.tracker.update(replace(self.first, timestamp=.1)))
        self.assertEqual((self.tracker.moves, self.tracker.idle_steps), (0, 0))

    def test_growth_requires_score_increment(self):
        """Não aceita um corpo aumentado sem evidência correspondente no placar."""
        self.env.step(0)
        invalid = replace(frame_from_game(self.env.game, .1), score=0)
        with self.assertRaisesRegex(TrackingLost, "score_growth"):
            self.tracker.update(invalid)
        with self.assertRaises(TrackingLost):
            self.tracker.observation()

    def test_capture_gap_requires_explicit_reinitialization(self):
        """Voltar a receber frames válidos não deve reativar um estado desatualizado."""
        with self.assertRaisesRegex(TrackingLost, "interval"):
            self.tracker.update(replace(self.first, timestamp=1.))
        with self.assertRaisesRegex(TrackingLost, "reinitialization"):
            self.tracker.update(replace(self.first, timestamp=1.1))
        self.tracker.initialize(replace(self.first, timestamp=1.2), self.env.game.snake)
        self.assertTrue(self.tracker.synced)

    def test_occluded_frame_blocks_decisions(self):
        """Menus ou percepção ambígua invalidam o rastreamento mesmo sem movimento."""
        with self.assertRaisesRegex(TrackingLost, "occluded"):
            self.tracker.update(replace(self.first, timestamp=.1, clear=False))

    def test_invalid_initial_order_is_rejected(self):
        """Mesmo conjunto de células não garante uma ordem inicial consistente."""
        with self.assertRaisesRegex(TrackingLost, "not_connected"):
            self.tracker.initialize(self.first, [(0, 2), (0, 0), (0, 1)])

    def test_entering_vacated_tail_remains_legal(self):
        """Uma curva em U permite entrar na casa que a cauda abandona."""
        game = self.env.game
        game.snake = [(1, 1), (1, 2), (2, 2), (2, 1)]
        game.direction, game.food, game.score = 0, (3, 3), 1
        self.tracker.initialize(frame_from_game(game, 0.), game.snake)
        self.env.step(2)
        self.assertTrue(self.tracker.update(frame_from_game(game, .1)))
        self.assertEqual(self.tracker.snake, tuple(game.snake))

    def test_unrelated_food_change_is_rejected(self):
        """Sorteio novo sem crescimento pode sinalizar reinício ou leitura errada."""
        self.env.step(1)
        invalid = replace(frame_from_game(self.env.game, .1), food=(3, 3))
        with self.assertRaisesRegex(TrackingLost, "food_changed"):
            self.tracker.update(invalid)


if __name__ == "__main__":
    unittest.main()
