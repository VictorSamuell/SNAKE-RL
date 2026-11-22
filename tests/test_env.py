"""Verifica o contrato com a biblioteca de RL e a reprodução das avaliações."""

import unittest

import numpy as np
from stable_baselines3.common.env_checker import check_env

from snake_rl.cli import evaluate
from snake_rl.env import SnakeEnv


class EnvironmentTests(unittest.TestCase):
    """Cobre observações, seeds e relatórios, sem exigir que a rede já jogue bem."""

    def test_gymnasium_and_sb3_contract(self):
        """Usa o verificador oficial do SB3 para validar espaços e retornos do ambiente."""
        check_env(SnakeEnv(4), warn=True)

    def test_seed_reproduces_observations(self):
        """Reset com a mesma seed precisa apagar o efeito de movimentos anteriores."""
        env = SnakeEnv()
        first, info = env.reset(seed=42)
        env.step(0)
        second, repeated_info = env.reset(seed=42)
        np.testing.assert_array_equal(first, second)
        self.assertEqual(info, repeated_info)
        self.assertTrue(env.observation_space.contains(second))

    def test_body_order_and_idle_clock_are_observable(self):
        """Confirma que a entrada distingue ordem do corpo e proximidade do limite."""
        env = SnakeEnv(4)
        env.reset(seed=1)
        obs = env._observation()
        body = obs[:16].reshape(4, 4)
        self.assertEqual(body[0, 0], 1 / 16)
        self.assertEqual(body[2, 0], 3 / 16)
        env.game.idle_steps = 32
        changed = env._observation()
        self.assertEqual(changed[-1], 0.5)
        self.assertTrue(env.observation_space.contains(changed))

    def test_evaluation_is_repeatable_and_reports_wins(self):
        """O ciclo conhecido permite conferir métricas e repetição do relatório completo."""
        report = evaluate("cycle", size=4, episodes=3, seed=10_000)
        self.assertEqual(report, evaluate("cycle", size=4, episodes=3, seed=10_000))
        self.assertEqual(report["wins"], 3)
        self.assertEqual(report["mean_score"], 13)
        self.assertEqual(report["mean_occupancy"], 1.0)

    def test_random_episode_can_be_replayed_independently(self):
        """A terceira partida de um lote deve ser reproduzível sozinha pela sua seed."""
        report = evaluate("random", size=4, episodes=3, seed=10_000)
        single = evaluate("random", size=4, episodes=1, seed=10_002)
        self.assertEqual(report["results"][2], single["results"][0])


if __name__ == "__main__":
    unittest.main()
