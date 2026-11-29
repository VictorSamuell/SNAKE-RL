"""Todos os dígitos, JPEG real e validação capturada após fixar os limites."""

import copy
import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from snake_rl.scoreboard import calibrate_profile, read_score


class CompleteScoreboardTests(unittest.TestCase):
    """O conjunto final não fornece templates nem ajusta limiares durante o teste."""

    @classmethod
    def setUpClass(cls):
        """Usa somente artefatos versionados e caminhos relativos ao repositório."""
        cls.root = Path(__file__).resolve().parents[1]
        cls.base = cls.root/"docs/images/google/score-20261129"
        cls.profile = json.loads((cls.root/"calibrations/google-score-all.json").read_text())

    def test_reproducible_calibration_contains_every_digit(self):
        """Reconstrói os templates e seus hashes sem ler o conjunto final."""
        labels = json.loads((self.root/"examples/google-score-labels-all.json").read_text())
        self.assertEqual(calibrate_profile(labels, self.root/"examples"), self.profile)
        self.assertEqual(self.profile["supported_digits"], list("0123456789"))

    def test_independent_real_sequence(self):
        """Confere 49 capturas de 0 a 25, incluindo dezenas e todos os dígitos."""
        samples = json.loads((self.base/"validation/samples.json").read_text())
        self.assertEqual(len(samples), 49)
        for sample in samples:
            with self.subTest(image=sample["image"]), Image.open(self.base/"validation"/sample["image"]) as image:
                result = read_score(np.asarray(image.convert("RGB")), self.profile, max_score=87)
                self.assertTrue(result["accepted"], result)
                self.assertEqual(result["value"], sample["score"])

    def test_ambiguous_templates_and_unseen_shape_are_rejected(self):
        """A tolerância não transforma qualquer símbolo no dígito mais próximo."""
        with Image.open(self.base/"validation/score-0-0.jpg") as image:
            rgb = np.array(image.convert("RGB"))
        profile = copy.deepcopy(self.profile)
        profile["templates"]["8"] = profile["templates"]["0"]
        self.assertEqual(read_score(rgb, profile, max_score=87)["reason"], "ambiguous_digit")
        x, y, w, h = self.profile["rect"]
        rgb[y:y+h, x:x+w] = [70, 110, 40]
        rgb[y+7:y+22, x+5:x+15] = 255  # Bloco cheio não é um dígito conhecido.
        self.assertEqual(read_score(rgb, self.profile, max_score=87)["reason"], "unknown_digit")

    def test_invalid_tolerances_are_not_accepted(self):
        """Impede configurar um leitor que aceite diferenças ilimitadas."""
        with Image.open(self.base/"validation/score-0-0.jpg") as image:
            rgb = np.array(image.convert("RGB"))
        for field, value in (("max_distance", 1), ("min_margin", 0)):
            profile = copy.deepcopy(self.profile)
            profile[field] = value
            with self.assertRaises(ValueError):
                read_score(rgb, profile, max_score=87)


if __name__ == "__main__":
    unittest.main()
