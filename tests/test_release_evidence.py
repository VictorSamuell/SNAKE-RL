"""Confere a integridade dos artefatos e a evidência visual das partidas completas."""

import hashlib
import gzip
import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from snake_rl.boards import PRESETS
from snake_rl.google_adapter import inspect_arena
from snake_rl.scoreboard import read_score


class ReleaseEvidenceTests(unittest.TestCase):
    """Os resultados publicados precisam continuar verificáveis no checkout."""

    def test_complete_google_games_have_score_and_full_arena_in_original_pixels(self):
        """Não aceita apenas a palavra vitória emitida pelo controlador."""
        root = Path(__file__).resolve().parents[1]
        report = json.loads((root/"benchmarks/google-release-validation.json").read_text(encoding="utf-8"))
        complete = [row for row in report["runs"] if row["full_board_verified_in_pixels"]]
        self.assertEqual(len(complete), 3)
        for row in complete:
            base = root/row["evidence_directory"]
            self.assertEqual(hashlib.sha256((base/"last.jpg").read_bytes()).hexdigest(), row["last_image_sha256"])
            self.assertEqual(hashlib.sha256((base/"events.jsonl").read_bytes()).hexdigest(), row["events_sha256"])
            self.assertEqual(row["config"]["clock_mode"], "stepped")
            self.assertEqual(row["config"]["frame_ms"], 64)
            profile = json.loads((base/"score-profile.json").read_text(encoding="utf-8"))
            with Image.open(base/"last.jpg") as image:
                rgb = np.asarray(image.convert("RGB"))
            score = read_score(rgb, profile, max_score=87)
            self.assertTrue(score["accepted"])
            self.assertEqual(score["value"], 87)
            arena = inspect_arena(rgb, row["config"]["rect"], PRESETS["google-small"])
            self.assertEqual(sum(cell["snake_fraction"] >= .55 for cell in arena["cells"]), 90)
            self.assertEqual(arena["food_candidates"], [])

    def test_bundled_model_matches_the_evaluated_artifact(self):
        """O arquivo para demonstração é exatamente o modelo da avaliação publicada."""
        root = Path(__file__).resolve().parents[1]
        provenance = json.loads((root/"benchmarks/dqn-4-provenance.json").read_text())
        model = root/"models/dqn-4-seed42-200k.zip"
        self.assertEqual(hashlib.sha256(model.read_bytes()).hexdigest(), provenance["model_sha256"])
        self.assertEqual(provenance["training_config"]["actual_steps"], 200000)

    def test_realtime_evidence_keeps_failures_and_verifies_two_full_games(self):
        """Confere logs originais, pixels finais e código fixo entre as duas vitórias."""
        root = Path(__file__).resolve().parents[1]
        winners = []
        for name in ("google-stream-development.json", "google-stream-validation.json"):
            report = json.loads((root/"benchmarks"/name).read_text(encoding="utf-8"))
            for row in report["runs"]:
                base = root/row["evidence_directory"]
                log = gzip.decompress((base/"events.jsonl.gz").read_bytes())
                self.assertEqual(hashlib.sha256(log).hexdigest(), row["events_uncompressed_sha256"])
                self.assertEqual(hashlib.sha256((base/"last.jpg").read_bytes()).hexdigest(), row["last_image_sha256"])
                events = [json.loads(line) for line in log.splitlines()]
                self.assertEqual(len(events), row["summary"]["frames"])
                self.assertEqual(events[-1]["reason"], row["summary"]["reason"])
                self.assertEqual(row["config"]["clock_mode"], "realtime")
                if not row["full_board_verified_in_pixels"]:
                    continue
                self.assertEqual(row["summary"]["status"], "completed")
                self.assertEqual(row["config"]["capture_backend"], "screencast")
                self.assertEqual(row["config"]["max_gap"], .25)
                profile = json.loads((base/"score-profile.json").read_text(encoding="utf-8"))
                with Image.open(base/"last.jpg") as image:
                    rgb = np.asarray(image.convert("RGB"))
                score = read_score(rgb, profile, max_score=87)
                self.assertTrue(score["accepted"])
                self.assertEqual(score["value"], 87)
                arena = inspect_arena(rgb, row["config"]["rect"], PRESETS["google-small"])
                self.assertEqual(sum(c["snake_fraction"] >= .55 for c in arena["cells"]), 90)
                self.assertEqual(arena["food_candidates"], [])
                winners.append(json.loads((base/"runtime.json").read_text())["source_sha256"])
        self.assertEqual(len(winners), 2)
        self.assertEqual(winners[0], winners[1])


if __name__ == "__main__":
    unittest.main()
