"""Placar no mesmo print: calibração explícita, rejeições e integração temporal."""

import copy
import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from snake_rl.boards import PRESETS, Board
from snake_rl.capture_audit import audit_capture
from snake_rl.scoreboard import calibrate_profile, read_score
from snake_rl.temporal import TemporalVision
from snake_rl.tracking import TrackingLost


def synthetic_score(text, profile):
    """Compõe máscaras conhecidas em uma imagem sintética, sem alterar fixtures reais."""
    width, height = profile["capture_size"]
    rgb = np.full((height, width, 3), [70, 110, 40], dtype=np.uint8)
    x, y, _, _ = profile["rect"]
    x, y = x+5, y+4
    for digit in text:
        rows = profile["templates"][digit][0]
        mask = np.asarray([[p == "1" for p in row] for row in rows])
        patch = rgb[y:y+mask.shape[0], x:x+mask.shape[1]]
        patch[mask] = [250, 250, 250]
        x += mask.shape[1]+4
    return rgb


class ScoreboardTests(unittest.TestCase):
    """Não aceita um placar posterior como substituto quando o print é ilegível."""

    @classmethod
    def setUpClass(cls):
        """Carrega apenas os dois dígitos cuja calibração foi documentada."""
        cls.root = Path(__file__).resolve().parents[1]
        cls.base = cls.root/"docs/images/google/continuous-01"
        cls.profile = json.loads((cls.root/"calibrations/google-score-01.json").read_text(encoding="utf-8"))

    def test_real_holdout_and_score_boundary(self):
        """Os outros 25 prints confirmam a transição entre 014 e 015, sem usar score_after."""
        calibrated = {"000", "017"}
        count = 0
        for index in range(27):
            if f"{index:03}" in calibrated:
                continue
            with self.subTest(frame=index), Image.open(self.base/f"{index:03}.jpg") as capture:
                result = read_score(np.asarray(capture.convert("RGB")), self.profile, max_score=252)
                self.assertTrue(result["accepted"], result)
                self.assertEqual(result["value"], int(index >= 15))
                count += 1
        self.assertEqual(count, 25)

    def test_calibration_is_reproducible_and_requires_labels(self):
        """O perfil versionado pode ser reconstruído e registra hashes das amostras."""
        labels = json.loads((self.root/"examples/google-score-labels.json").read_text(encoding="utf-8"))
        result = calibrate_profile(labels, self.root/"examples")
        self.assertEqual(result, self.profile)
        self.assertEqual(result["supported_digits"], ["0", "1"])
        labels["samples"][0]["score"] = 12
        with self.assertRaisesRegex(ValueError, "Quantidade de simbolos"):
            calibrate_profile(labels, self.root/"examples")

    def test_multiple_known_digits_and_board_limit(self):
        """Composição de dígitos funciona, sem alegar validação real de placares maiores."""
        image = synthetic_score("101", self.profile)
        self.assertEqual(read_score(image, self.profile, max_score=252)["value"], 101)
        self.assertEqual(read_score(image, self.profile, max_score=87)["reason"], "score_above_board_limit")
        image = synthetic_score("01", self.profile)
        self.assertEqual(read_score(image, self.profile, max_score=252)["reason"], "unexpected_leading_zero")

    def test_unknown_and_ambiguous_symbols_are_rejected(self):
        """Até um padrão parecido deixa de ser conhecido se mudar um pixel da máscara."""
        image = synthetic_score("0", self.profile)
        x, y, _, _ = self.profile["rect"]
        image[y+10, x+9] = [250, 250, 250]
        result = read_score(image, self.profile, max_score=252)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["reason"], "unknown_digit")
        ambiguous = copy.deepcopy(self.profile)
        ambiguous["templates"]["8"] = ambiguous["templates"]["0"]
        result = read_score(synthetic_score("0", self.profile), ambiguous, max_score=252)
        self.assertEqual(result["reason"], "ambiguous_digit")

    def test_hidden_clipped_and_resized_score_are_rejected(self):
        """Recorte vazio, dígito encostado na borda e geometria diferente não fornecem valor."""
        image = synthetic_score("0", self.profile)
        resized = image[:-1]
        self.assertEqual(read_score(resized, self.profile, max_score=252)["reason"], "capture_geometry_changed")
        blank = np.zeros_like(image)
        self.assertEqual(read_score(blank, self.profile, max_score=252)["reason"], "score_not_visible")
        x, y, _, _ = self.profile["rect"]
        image[y, x] = [255, 255, 255]
        self.assertEqual(read_score(image, self.profile, max_score=252)["reason"], "score_touches_crop_boundary")

    def test_audit_reports_disagreement_without_changing_timing(self):
        """A nova leitura corrige o placar do quadro 014, mantendo as duas lacunas reais."""
        document = json.loads((self.base/"capture.json").read_text(encoding="utf-8"))
        report = audit_capture(document, self.base, PRESETS["google-normal"],
                               (255, 220, 595, 525), score_profile=self.profile)
        self.assertEqual([i for i, e in enumerate(report["events"]) if e["score_after_disagrees"]], [14])
        self.assertEqual(report["events"][14]["pixel_score"]["value"], 0)
        self.assertEqual(report["events"][14]["score_after"], 1)
        self.assertEqual([v["frame"] for v in report["timing"]["gap_violations"]], [1, 15])

    def test_temporal_tracker_uses_pixels_for_growth(self):
        """Crescimento usa o placar do mesmo array da arena e bloqueia leitura ausente."""
        from test_temporal import draw_state
        profile = copy.deepcopy(self.profile)
        profile.update(capture_size=[240, 280], rect=[0, 0, 80, 32])
        tracker = TemporalVision(Board(6, 6), (0, 40, 240, 240), score_profile=profile)
        body = [(3, 2), (2, 2), (1, 2)]
        first = synthetic_score("0", profile)
        first[40:] = draw_state(body, food=(4, 2))
        result = tracker.initialize(first, timestamp=0, ordered_body=body)
        self.assertEqual(result["score_source"], "same_image_pixels")
        grown = [(4, 2), *body]
        second = synthetic_score("1", profile)
        second[40:] = draw_state(grown)
        result = tracker.observe(second, timestamp=.1)
        self.assertEqual(result["last_confirmed_score"], 1)
        self.assertEqual(result["body_hypothesis"], [list(p) for p in grown])
        self.assertTrue(result["decision_due"])
        second[:40] = [70, 110, 40]
        with self.assertRaisesRegex(TrackingLost, "unreadable_pixel_score"):
            tracker.observe(second, timestamp=.15)
        with self.assertRaises(TrackingLost):
            tracker.observation()

    def test_pixel_mode_rejects_external_score(self):
        """Não há mistura silenciosa do placar externo com o modo de leitura por pixels."""
        tracker = TemporalVision(PRESETS["google-normal"], (255, 220, 595, 525), score_profile=self.profile)
        with Image.open(self.base/"000.jpg") as capture:
            with self.assertRaisesRegex(TrackingLost, "external_score_conflicts"):
                tracker.initialize(np.asarray(capture.convert("RGB")), timestamp=0, score=1,
                                   ordered_body=[(3, 7), (2, 7), (1, 7)])


if __name__ == "__main__":
    unittest.main()
