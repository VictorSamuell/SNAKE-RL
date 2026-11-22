"""Casos de borda das regras; não dependem de rede neural nem de janela gráfica."""

import unittest

from snake_rl.core import CycleAgent, DIRECTIONS, SnakeGame, hamiltonian_cycle


class GameTests(unittest.TestCase):
    """Protege determinismo, crescimento, colisões e condições de término."""

    def test_seed_replays_entire_trajectory(self):
        """Mesmas ações e seed devem repetir estados e recompensas, não só a fruta inicial."""
        a, b = SnakeGame(), SnakeGame()
        a.reset(seed=17)
        b.reset(seed=17)
        policy = CycleAgent(8)
        for _ in range(300):
            self.assertEqual((a.snake, a.food), (b.snake, b.food))
            action = policy.act(a)
            self.assertEqual(a.step(action), b.step(action))

    def test_food_grows_body_and_never_spawns_on_it(self):
        """Comer acrescenta exatamente um segmento e a próxima fruta fica fora do corpo."""
        game = SnakeGame()
        game.food = (0, 3)
        result = game.step(0)
        self.assertEqual((len(game.snake), game.score, result.reward), (4, 1, 1.0))
        self.assertNotIn(game.food, game.snake)

    def test_wall_terminates_and_requires_reset(self):
        """Colidir encerra naturalmente e impede continuar um episódio já terminado."""
        game = SnakeGame()
        result = game.step(2)  # Virar à direita quando aponta para baixo leva à borda esquerda.
        self.assertTrue(result.terminated)
        self.assertFalse(result.truncated)
        self.assertEqual(result.reason, "wall")
        with self.assertRaises(RuntimeError):
            game.step(0)

    def test_moving_into_vacated_tail_is_legal(self):
        """A casa da cauda fica livre no mesmo movimento, desde que não haja crescimento."""
        game = SnakeGame()
        game.snake = [(1, 1), (1, 2), (2, 2), (2, 1)]
        game.direction = 0
        game.food = (7, 7)
        result = game.step(2)
        self.assertFalse(result.terminated)
        self.assertEqual(game.snake[0], (2, 1))
        self.assertEqual(len(set(game.snake)), 4)

    def test_moving_into_body_is_fatal(self):
        """O caso visualmente parecido é fatal quando a casa pertence ao meio do corpo."""
        game = SnakeGame()
        game.snake = [(1, 1), (1, 2), (2, 2), (2, 1), (2, 0)]
        game.direction = 0
        game.food = (7, 7)
        self.assertEqual(game.step(2).reason, "body")

    def test_idle_cutoff_is_truncation(self):
        """Limite sem comida deve ser truncation, pois não equivale a uma colisão."""
        game = SnakeGame()
        game.food = (7, 7)
        game.idle_steps = game.max_idle_steps - 1
        result = game.step(0)
        self.assertTrue(result.truncated)
        self.assertFalse(result.terminated)
        self.assertEqual(result.reason, "timeout")

    def test_last_food_wins_without_spawning_on_full_board(self):
        """A última casa encerra com vitória, sem tentar sortear de uma lista vazia."""
        game = SnakeGame(4)
        cycle = hamiltonian_cycle(4)
        # Monta uma posição válida a uma fruta da vitória, evitando um treino.
        game.snake = list(reversed(cycle[:-1]))
        game.food = cycle[-1]
        game.score = len(game.snake) - 3
        head, neck = game.snake[:2]
        game.direction = DIRECTIONS.index((head[0] - neck[0], head[1] - neck[1]))
        result = game.step(CycleAgent(4).act(game))
        self.assertEqual(result.reason, "win")
        self.assertEqual(result.reward, 10.0)
        self.assertEqual(len(game.snake), 16)
        self.assertIsNone(game.food)

    def test_cycle_fills_multiple_board_sizes_and_food_seeds(self):
        """Exercita partidas completas do ciclo em diferentes tamanhos e sorteios."""
        for size in (4, 6, 8):
            for seed in range(5):
                with self.subTest(size=size, seed=seed):
                    game, policy = SnakeGame(size), CycleAgent(size)
                    game.reset(seed)
                    # Limite finito para que uma regressão não deixe o teste travado.
                    # São menos de área frutas, com no máximo uma volta por fruta.
                    for _ in range(size**4):
                        result = game.step(policy.act(game))
                        if result.terminated or result.truncated:
                            break
                    self.assertEqual(game.reason, "win")
                    self.assertEqual(game.score, size * size - 3)

    def test_invalid_action_does_not_advance_game(self):
        """Entradas fora das três ações devem falhar antes de modificar a partida."""
        game = SnakeGame()
        before = list(game.snake)
        with self.assertRaises(ValueError):
            game.step(9)
        self.assertEqual(game.steps, 0)
        self.assertEqual(game.snake, before)


if __name__ == "__main__":
    unittest.main()
