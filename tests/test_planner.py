"""Contratos da busca: menor rota estática e movimentos legais com crescimento."""

import unittest

from snake_rl.boards import Board
from snake_rl.core import DIRECTIONS, SnakeGame, TURNS
from snake_rl.planner import advance, choose_direction, shortest_path, GoogleCyclePlanner


class PlannerTests(unittest.TestCase):
    """Verifica regras independentes da animação e sem alegar vitória garantida."""

    def test_google_cycle_enters_and_fills_small_board(self):
        """Verifica entrada e ciclo em cinco sorteios, sem confundir com teste no Google."""
        for seed in range(5):
            game = SnakeGame(board=Board(10, 9))
            game.reset(seed)
            game.snake = [(3, 4), (2, 4), (1, 4)]
            game.direction, game.food = 1, (7, 4)
            agent = GoogleCyclePlanner(game.board)
            for _ in range(10000):
                direction, reason = agent.choose(game.snake, game.food, game.direction)
                self.assertIsNotNone(direction, reason)
                action = {0: 0, 3: 1, 1: 2}[(direction-game.direction) % 4]
                result = game.step(action)
                if result.terminated or result.truncated:
                    break
            self.assertEqual(game.reason, "win")
            self.assertEqual(game.score, 87)

    def test_shortest_path_detour_and_unreachable(self):
        """A barreira obriga um desvio de seis passos; fechá-la remove toda rota."""
        board = Board(4, 4)
        blocked = {(1, 0), (1, 1)}
        route = shortest_path((0, 0), (2, 0), blocked, board)
        self.assertEqual(len(route), 6)
        self.assertEqual(route[-1], (2, 0))
        self.assertFalse(set(route) & blocked)
        self.assertIsNone(shortest_path((0, 0), (2, 0), {(1, y) for y in range(4)}, board))
        self.assertEqual(shortest_path((0, 0), (0, 0), set(), board), [])

    def test_tail_moves_only_without_food(self):
        """Entrar na cauda que sai é válido, mas crescer nessa casa causa colisão."""
        body = ((1, 1), (1, 2), (0, 2), (0, 1))
        self.assertEqual(advance(body, body[-1], (3, 3)), (body[-1], *body[:-1]))
        self.assertIsNone(advance(body, body[-1], body[-1]))
        self.assertEqual(len(advance(body, (2, 1), (2, 1))), 5)
        self.assertIsNone(advance(body, (1, 2), (3, 3)))

    def test_open_food_and_trapped_head(self):
        """Busca aceita comida com fuga e informa quando não há movimento possível."""
        board = Board(4, 4)
        self.assertEqual(choose_direction(((2, 1), (1, 1), (0, 1)), (3, 1), 1, board),
                         (1, "food_path_with_tail_escape"))
        body = ((0, 0), (1, 0), (1, 1), (0, 1), (0, 2))
        self.assertEqual(choose_direction(body, (3, 3), 3, board), (None, "no_legal_move"))

    def test_reachable_states_never_choose_collision_or_reverse(self):
        """Compara decisões com as regras independentes do simulador em dez partidas."""
        decisions = 0
        for seed in range(10):
            game = SnakeGame(4)
            game.reset(seed=seed)
            for _ in range(300):
                candidate, _ = choose_direction(game.snake, game.food, game.direction, game.board)
                if candidate is None:
                    break
                relative = (candidate-game.direction) % 4
                self.assertNotEqual(relative, 2)
                dx, dy = DIRECTIONS[candidate]
                target = (game.snake[0][0]+dx, game.snake[0][1]+dy)
                self.assertTrue(0 <= target[0] < 4 and 0 <= target[1] < 4)
                self.assertIsNotNone(advance(tuple(game.snake), target, game.food))
                result = game.step(TURNS.index(relative if relative != 3 else -1))
                decisions += 1
                if result.terminated or result.truncated:
                    break
        self.assertGreater(decisions, 30)


if __name__ == "__main__":
    unittest.main()

