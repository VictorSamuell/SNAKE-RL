"""Audita o bloqueio e a emissão de decisões ao reproduzir detecções gravadas."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from snake_rl.replay import replay


class ReplayTests(unittest.TestCase):
    """Assegura que quadros repetidos e inválidos não produzam comandos extras."""

    def setUp(self):
        """Carrega o exemplo explicitamente sintético, compartilhado com a documentação."""
        path = Path(__file__).resolve().parents[1] / "examples/tracking-demo.json"
        self.document = json.loads(path.read_text(encoding="utf-8"))

    def test_replay_counts_moves_without_policy(self):
        """Quatro capturas contêm dois movimentos e nenhuma tecla sem modelo."""
        report = replay(self.document)
        self.assertFalse(report["blocked"])
        self.assertEqual(report["events"][-1]["moves"], 2)
        self.assertTrue(all(event["key"] is None for event in report["events"]))

    def test_duplicate_frame_does_not_request_another_action(self):
        """Só o estado inicial e as duas transições novas consultam a política."""
        policy = Mock(return_value=0)
        with patch("snake_rl.replay.make_policy", return_value=policy):
            report = replay(self.document, model_path="test-double.zip")
        self.assertEqual(policy.call_count, 3)
        self.assertIsNone(report["events"][2]["key"])
        self.assertEqual(report["events"][-1]["key"], "ArrowRight")

    def test_failure_stops_processing_and_predictions(self):
        """Uma captura encoberta interrompe a sequência, mesmo com quadros válidos depois."""
        self.document["frames"][1]["clear"] = False
        policy = Mock(return_value=0)
        with patch("snake_rl.replay.make_policy", return_value=policy):
            report = replay(self.document, model_path="test-double.zip")
        self.assertTrue(report["blocked"])
        self.assertEqual(report["processed_frames"], 2)
        self.assertEqual(policy.call_count, 1)
        self.assertIsNone(report["events"][-1]["key"])


if __name__ == "__main__":
    unittest.main()
