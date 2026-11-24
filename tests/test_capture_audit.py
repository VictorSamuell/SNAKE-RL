"""Regressões encontradas em uma sequência real com maçã, curva e colisão."""

import copy
import json
from pathlib import Path
import unittest

import numpy as np

from snake_rl.boards import PRESETS, Board
from snake_rl.capture_audit import audit_capture, audit_timing
from snake_rl.temporal import TemporalVision
from snake_rl.tracking import TrackingLost
from snake_rl.vision import detect_frame


class CaptureAuditTests(unittest.TestCase):
    """Não confunde olhar com movimento nem leitura posterior com placar do print."""

    @classmethod
    def setUpClass(cls):
        """Lê a sequência versionada uma vez, mantendo os horários originais."""
        cls.base = Path(__file__).resolve().parents[1]/"docs/images/google/continuous-01"
        cls.document = json.loads((cls.base/"capture.json").read_text(encoding="utf-8"))
        cls.report = audit_capture(cls.document, cls.base, PRESETS["google-normal"],
                                   (255, 220, 595, 525))

    def test_real_upward_motion_is_not_pupil_gaze(self):
        """Nos doze quadros após a curva, o corpo sobe embora as pupilas olhem para baixo."""
        events = self.report["events"]
        for event in events[15:]:
            self.assertEqual(len(event["eye_pairs"]), 1)
            self.assertEqual(event["eye_pairs"][0]["direction_candidate"], 0)
        # A própria trajetória observada confirma a direção vertical nas imagens.
        centers = [e["eye_pairs"][0]["center_cells"][1] for e in events[15:]]
        self.assertTrue(all(a > b for a, b in zip(centers, centers[1:])))
        self.assertEqual(self.report["missing_eye_frames"], [13, 14])

    def test_capture_gaps_and_score_latency_are_preserved(self):
        """O print 014 ainda mostra zero, enquanto a acessibilidade posterior já informa um."""
        timing = self.report["timing"]
        self.assertEqual([v["frame"] for v in timing["gap_violations"]], [1, 15])
        self.assertGreater(timing["end_gap_max_seconds"], .30)
        self.assertGreater(timing["score_read_delay_max_seconds"], 0)
        self.assertEqual(self.report["events"][14]["score_after"], 1)
        self.assertTrue(all(not e["score_synchronized_with_pixels"] for e in self.report["events"]))
        self.assertTrue(all(not e["ready_for_online_control"] for e in self.report["events"]))

    def test_clock_validation_rejects_fabricated_timelines(self):
        """Tempos sobrepostos, não finitos ou placar anterior ao print são inválidos."""
        records = [{"image": "a", "start": 0., "end": .01, "score_read_end": .02},
                   {"image": "b", "start": .03, "end": .04, "score_read_end": .05}]
        self.assertEqual(audit_timing(records)["gap_violations"], [])
        for field, value in (("start", 0), ("end", float("nan")), ("score_read_end", 0)):
            bad = copy.deepcopy(records)
            bad[1][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit_timing(bad)

    def test_neck_on_both_sides_remains_ambiguous(self):
        """Em corpo apertado, azul dos dois lados não pode virar direção inventada."""
        from test_vision import synthetic_frame
        rgb = synthetic_frame()
        rgb[82:118, 162:238] = [60, 110, 240]
        result = detect_frame(rgb, (0, 0, 240, 240), Board(6, 6), timestamp=0, score=0)
        self.assertIsNone(result.report["eye_pairs"][0]["direction_candidate"])
        self.assertIn("ambiguous_body_direction", result.report["reasons"])
        tracker = TemporalVision(Board(6, 6), (0, 0, 240, 240))
        with self.assertRaisesRegex(TrackingLost, "ambiguous_body_direction"):
            tracker.initialize(rgb, timestamp=0, score=0, ordered_body=[(3, 2), (2, 2), (1, 2)])

    def test_replay_keeps_first_real_gap_blocked(self):
        """Corrigir os olhos não autoriza atravessar os quadros perdidos no início."""
        from PIL import Image
        tracker = TemporalVision(PRESETS["google-normal"], (255, 220, 595, 525))
        with Image.open(self.base/"000.jpg") as capture:
            tracker.initialize(np.asarray(capture.convert("RGB")),
                               timestamp=self.document["records"][0]["end"], score=0,
                               ordered_body=[(3, 7), (2, 7), (1, 7)])
        with Image.open(self.base/"001.jpg") as capture:
            with self.assertRaisesRegex(TrackingLost, "invalid_capture_interval"):
                tracker.observe(np.asarray(capture.convert("RGB")),
                                timestamp=self.document["records"][1]["end"], score=0)


if __name__ == "__main__":
    unittest.main()
