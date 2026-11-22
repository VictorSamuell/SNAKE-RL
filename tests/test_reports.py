"""Confere persistência de resultados e compatibilidade geométrica dos modelos."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from stable_baselines3 import DQN

from snake_rl.boards import Board
from snake_rl.cli import evaluate, make_policy, save_report
from snake_rl.env import SnakeEnv


class ReportTests(unittest.TestCase):
    """Garante que novos experimentos preservem o histórico e possam ser lidos."""

    def test_report_roundtrip_and_no_overwrite(self):
        """Salvar duas vezes no mesmo caminho deve preservar o primeiro relatório."""
        report = evaluate("random", 8, 3, 10000)
        with tempfile.TemporaryDirectory() as folder:
            path = save_report(report, Path(folder) / "evaluation.json")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), report)
            with self.assertRaises(FileExistsError):
                save_report({**report, "wins": 99}, path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), report)

    def test_cli_saves_each_evaluation_without_out(self):
        """Duas execuções criam JSONs separados com a quantidade solicitada de partidas."""
        with tempfile.TemporaryDirectory() as folder:
            for _ in range(2):
                result = subprocess.run(
                    [sys.executable, "-m", "snake_rl.cli", "evaluate", "--agent", "random",
                     "--preset", "google-normal", "--episodes", "3", "--seed", "20000"],
                    cwd=folder, capture_output=True, text=True, check=True,
                )
                self.assertIn("Relatorio salvo em:", result.stdout)
            paths = list(Path(folder).glob("runs/evaluations/*.json"))
            self.assertEqual(len(paths), 2)
            for path in paths:
                report = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual((report["width"], report["height"]), (17, 15))
                self.assertEqual(report["episodes"], 3)
                self.assertEqual([row["seed"] for row in report["results"]],
                                 [20000, 20001, 20002])

    def test_cli_explains_unsupported_cycle(self):
        """O preset Normal com cycle falha com orientação, sem abrir uma janela."""
        result = subprocess.run(
            [sys.executable, "-m", "snake_rl.cli", "watch", "--preset", "google-normal"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("dois lados impares", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_model_rejects_different_geometry_even_with_same_area(self):
        """4×6 e 6×4 têm vetores do mesmo tamanho, mas não o mesmo mapa de vizinhos."""
        env = SnakeEnv(board=Board(4, 6))
        model = DQN("MlpPolicy", env, buffer_size=16, device="cpu")
        model.snake_board = {"width": 4, "height": 6}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "model.zip"
            model.save(path)
            policy = make_policy("dqn", env, 42, path)
            obs, _ = env.reset(seed=42)
            self.assertTrue(env.action_space.contains(policy(obs)))
            with self.assertRaisesRegex(ValueError, "outras dimensoes"):
                make_policy("dqn", SnakeEnv(board=Board(6, 4)), 42, path)

    def test_legacy_square_models_still_load_only_on_square_boards(self):
        """Modelos antigos não têm metadados; não devem ser reutilizados em retângulos."""
        env = SnakeEnv(8)
        model = DQN("MlpPolicy", env, buffer_size=16, device="cpu")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.zip"
            model.save(path)
            self.assertTrue(callable(make_policy("dqn", env, 42, path)))
            with self.assertRaisesRegex(ValueError, "Modelo antigo"):
                make_policy("dqn", SnakeEnv(board=Board(4, 16)), 42, path)


if __name__ == "__main__":
    unittest.main()
