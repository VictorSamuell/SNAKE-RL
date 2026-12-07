"""Regressões isoladas das piscadas e curvas em capturas reais do cliente."""

import json
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from snake_rl.live import VisualPilot
from snake_rl.vision import _eye_pairs, _pixel_nose_pairs


class LiveMarkerTests(unittest.TestCase):
    """Não confunde recuperar uma imagem gravada com vencer uma partida nova."""

    def setUp(self):
        """Usa o início e o perfil reais, com a configuração da captura histórica."""
        root = Path(__file__).resolve().parents[1]
        self.base = root/"docs/images/google/control-regressions"
        config = json.loads((self.base/"config.json").read_text(encoding="utf-8"))
        profile = json.loads((root/"calibrations/google-score-all.json").read_text(encoding="utf-8"))
        self.pilot = VisualPilot(config, profile)
        self.pilot.process(self.frame("start.jpg"), 0)

    def frame(self, name):
        """Abre o JPEG original sem alterar seus pixels para favorecer a detecção."""
        with Image.open(self.base/name) as image:
            return np.asarray(image.convert("RGB"))

    def test_nose_survives_real_blink(self):
        """As narinas continuam visíveis quando o par branco de olhos desaparece."""
        rgb = self.frame("blink.jpg")
        arena = rgb[221:743, 263:843].astype(np.int16)
        self.assertEqual(_eye_pairs(arena, 58, 58), [])
        noses = _pixel_nose_pairs(arena, 58, 58)
        self.assertEqual(len(noses), 1)
        self.assertEqual(noses[0]["movement_axis"], "horizontal")
        np.testing.assert_allclose(noses[0]["center_cells"], [9.672, 4.491], atol=.02)
        self.pilot.body = ((8, 4), (7, 4), (6, 4), (5, 4))
        self.pilot.score, self.pilot.moves = 1, 5
        self.pilot.food = (4, 6)
        event = self.pilot.process(rgb, .1)
        self.assertEqual(event["position_source"], "pixel_nose")
        self.assertEqual(event["head"], [9, 4])

    def test_transient_diagonal_waits_without_changing_body(self):
        """O frame que interrompeu a partida de 26 maçãs ainda está girando."""
        before = json.loads((self.base/"before-turn.json").read_text(encoding="utf-8"))
        pilot = self.pilot
        pilot.body = tuple(map(tuple, before["body"]))
        pilot.direction, pilot.last_command = before["direction"], before["chosen_direction"]
        pilot.score, pilot.moves = before["score"], before["moves"]
        pilot.food = tuple(before["food"])
        body = pilot.body
        event = pilot.process(self.frame("turn.jpg"), .1)
        self.assertEqual(event["status"], "waiting_for_turn")
        self.assertIsNone(event["key"])
        self.assertEqual(pilot.body, body)

    def test_frequent_frames_do_not_hide_stalled_motion(self):
        """Receber o mesmo desenho sem movimento não pode manter o piloto ativo."""
        self.pilot.last_time = 1.0
        self.assertEqual(self.pilot.process(self.frame("start.jpg"), 1.1)["reason"], "motion_stalled")

    def test_stationary_start_pose_waits_for_motion_but_has_a_deadline(self):
        """A calibração de movimento não transforma a pose inicial em colisão."""
        self.pilot.moving_offset = -.8
        self.pilot.position_lead = .05
        original_body = self.pilot.body
        for tick in range(1, 11):
            event = self.pilot.process(self.frame("start.jpg"), tick/10)
            self.assertEqual(event["status"], "waiting_for_start")
            self.assertIsNone(event["key"])
            self.assertEqual(self.pilot.body, original_body)
        self.assertEqual(self.pilot.process(self.frame("start.jpg"), 1.1)["reason"], "motion_stalled")

    def test_eating_animation_cannot_reverse_a_confirmed_growth(self):
        """No JPEG real, o placar já é 3 mas os olhos ainda sugerem a casa anterior."""
        before = json.loads((self.base/"before-growth-pose.json").read_text())
        pilot = self.pilot
        pilot.body = tuple(map(tuple, before["body"]))
        pilot.direction = pilot.last_command = before["direction"]
        pilot.score, pilot.moves = before["score"], before["moves"]
        pilot.food = None
        pilot.moving_offset, pilot.position_lead = -.8, .05
        body = pilot.body
        for tick in range(1, 11):
            event = pilot.process(self.frame("after-growth.jpg"), tick/10)
            self.assertEqual(event["status"], "waiting_for_animation")
            self.assertIsNone(event["key"])
            self.assertEqual(pilot.body, body)
            self.assertEqual(pilot.score, 3)
        self.assertEqual(pilot.process(self.frame("after-growth.jpg"), 1.1)["reason"], "motion_stalled")


if __name__ == "__main__":
    unittest.main()
