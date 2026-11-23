"""Verifica pixels sintéticos controlados e recusas nas capturas reais versionadas."""

from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from snake_rl.boards import Board, PRESETS
from snake_rl.tracking import TrackingLost
from snake_rl.vision import VisualTracker, detect_frame


def synthetic_frame(cell=40, head_x=3):
    """Desenha um padrão de teste declarado sintético, com olhos e pupilas à direita."""
    rgb = np.full((6*cell, 6*cell, 3), [170, 210, 70], dtype=np.uint8)
    margin = max(1, round(.05*cell))
    for x in range(head_x-2, head_x+1):
        rgb[2*cell+margin:3*cell-margin, x*cell+margin:(x+1)*cell-margin] = [60, 110, 240]
    rgb[4*cell+3:5*cell-3, 5*cell+3:6*cell-3] = [235, 60, 20]
    yy, xx = np.indices(rgb.shape[:2])
    for cy in (2.23*cell, 2.77*cell):
        cx = (head_x+.5)*cell
        rgb[(xx-cx)**2 + (yy-cy)**2 < (.14*cell)**2] = [250, 250, 250]
        rgb[(xx-cx-.08*cell)**2 + (yy-cy)**2 < (.055*cell)**2] = [30, 60, 150]
    return rgb


class VisionTests(unittest.TestCase):
    """Exige evidência visual independente e bloqueia reutilização de estado perdido."""

    def test_head_and_body_in_four_directions_and_scales(self):
        """O detector não pode decorar a orientação e o tamanho de um único print."""
        for cell in (20, 40, 60):
            rgb = synthetic_frame(cell)
            head = (3, 2)
            for rotation in range(4):
                with self.subTest(cell=cell, rotation=rotation):
                    result = detect_frame(rgb, (0, 0, cell*6, cell*6), Board(6, 6),
                                          timestamp=0, score=0)
                    self.assertIsNotNone(result.frame, result.report)
                    self.assertEqual(result.frame.head, head)
                    self.assertEqual(result.report["eye_pairs"][0]["direction_candidate"], (1-rotation)%4)
                    self.assertFalse(result.report["ready_for_dqn"])
                rgb = np.rot90(rgb)
                head = (head[1], 5-head[0])

    def test_bridge_movement_duplicate_and_visual_loss(self):
        """Uma imagem ruim revoga a observação, mesmo após movimentos válidos."""
        bridge = VisualTracker(Board(6, 6), (0, 0, 240, 240))
        first = synthetic_frame()
        body = [(3, 2), (2, 2), (1, 2)]
        report = bridge.observe(first, timestamp=0, score=0, initial_body=body)
        self.assertEqual(report["tracking_status"], "initialized")
        moved = bridge.observe(synthetic_frame(head_x=4), timestamp=.1, score=0)
        self.assertTrue(moved["moved"])
        duplicate = bridge.observe(synthetic_frame(head_x=4), timestamp=.15, score=0)
        self.assertFalse(duplicate["moved"])
        bad = synthetic_frame(head_x=4)
        bad[0:20, 0:20] = [60, 110, 240]
        rejected = bridge.observe(bad, timestamp=.18, score=0)
        self.assertIn("partial_body_cells", rejected["reasons"])
        with self.assertRaises(TrackingLost):
            bridge.tracker.observation()
        with self.assertRaises(TrackingLost):
            bridge.observe(synthetic_frame(head_x=4), timestamp=.19, score=0)

    def test_missing_eyes_food_score_and_occlusion_block(self):
        """Cor azul sozinha, placar inconsistente e quadro obstruído não são estados."""
        for kind in ("eyes", "food", "score", "occlusion"):
            rgb = synthetic_frame()
            if kind == "eyes":
                rgb[80:120, 120:160] = [60, 110, 240]
            if kind == "food":
                rgb[160:200, 200:240] = [170, 210, 70]
            with self.subTest(kind=kind):
                result = detect_frame(rgb, (0, 0, 240, 240), Board(6, 6), timestamp=0,
                                      score=int(kind == "score"), clear=kind != "occlusion")
                self.assertIsNone(result.frame)

    def test_calibration_error_invalidates_previous_state(self):
        """Mudar o recorte para fora da captura não pode manter sincronização antiga."""
        bridge = VisualTracker(Board(6, 6), (0, 0, 240, 240))
        bridge.observe(synthetic_frame(), timestamp=0, score=0,
                       initial_body=[(3, 2), (2, 2), (1, 2)])
        bridge.rect = (0, 0, 300, 300)
        with self.assertRaises(ValueError):
            bridge.observe(synthetic_frame(), timestamp=.1, score=0)
        self.assertFalse(bridge.tracker.synced)

    def test_interpolated_head_is_rejected(self):
        """Uma translação de um quarto de casa não deve virar movimento discreto."""
        rgb = np.roll(synthetic_frame(), 10, axis=1)
        result = detect_frame(rgb, (0, 0, 240, 240), Board(6, 6), timestamp=0, score=0)
        self.assertIsNone(result.frame)
        self.assertIn("head_between_cells", result.report["reasons"])

    def test_eye_direction_cannot_override_body_direction(self):
        """Olhos à direita sobre um corpo que aponta à esquerda perdem sincronização."""
        rgb = synthetic_frame()
        # Coloca pescoço e cauda à direita; a cabeça mantém pupilas à direita.
        rgb[80:120, 40:120] = [170, 210, 70]
        rgb[82:118, 162:198] = [60, 110, 240]
        rgb[82:118, 202:238] = [60, 110, 240]
        bridge = VisualTracker(Board(6, 6), (0, 0, 240, 240))
        with self.assertRaisesRegex(TrackingLost, "eye_direction_disagrees_with_body"):
            bridge.observe(rgb, timestamp=0, score=0,
                           initial_body=[(3, 2), (4, 2), (5, 2)])
        self.assertFalse(bridge.tracker.synced)

    def test_real_google_captures_remain_blocked(self):
        """Os prints reais têm segmentos parciais: não declarar sucesso por arredondamento."""
        root = Path(__file__).resolve().parents[1] / "docs/images/google"
        captures = [root / "03-deteccao-inicial.jpg", *sorted(root.glob("04-movimento-*.jpg"))]
        self.assertEqual(len(captures), 9)
        for path in captures:
            with self.subTest(image=path.name), Image.open(path) as capture:
                result = detect_frame(np.asarray(capture.convert("RGB")), (255, 220, 595, 525),
                                      PRESETS["google-normal"], timestamp=0, score=0)
                self.assertEqual(len(result.report["eye_pairs"]), 1)
                self.assertEqual(result.report["eye_pairs"][0]["direction_candidate"], 1)
                self.assertEqual(result.report["food_candidates"], [[12, 7]])
                self.assertIsNone(result.frame)
                self.assertTrue({"partial_body_cells", "body_length_score_mismatch"}
                                .intersection(result.report["reasons"]))


if __name__ == "__main__":
    unittest.main()
