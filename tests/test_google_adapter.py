"""Testa a interface visual sem depender de uma partida online ou de temporização."""

import unittest
import numpy as np
from snake_rl.boards import Board
from snake_rl.google_adapter import action_to_key, direction_from_heads, inspect_arena


class GoogleAdapterTests(unittest.TestCase):
    """Garante limites de calibração e recusa inferir estados que não foram observados."""

    def test_relative_actions_follow_current_direction(self):
        """Virar à esquerda quando aponta para baixo deve enviar seta para a direita."""
        self.assertEqual(action_to_key(2, 1), "ArrowRight")
        self.assertEqual(action_to_key(1, 0), "ArrowRight")
        self.assertEqual(action_to_key(0, 1), "ArrowLeft")
        with self.assertRaises(ValueError):
            action_to_key(2, 3)

    def test_missed_frames_are_rejected(self):
        """Um salto de duas casas não deve ser tratado como uma transição observada."""
        self.assertEqual(direction_from_heads((3, 7), (4, 7)), 1)
        with self.assertRaises(ValueError):
            direction_from_heads((3, 7), (5, 7))

    def test_color_detection_does_not_fabricate_body_order(self):
        """Detectar comida não basta para autorizar uma ação da rede."""
        rgb = np.zeros((40, 40, 3), dtype=np.uint8)
        rgb[:] = [170, 210, 70]
        rgb[10:20, 20:30] = [230, 70, 20]
        report = inspect_arena(rgb, (0, 0, 40, 40), Board(4, 4))
        self.assertEqual(report["food_candidates"], [[2, 1]])
        self.assertFalse(report["ready_for_dqn"])
        self.assertIn("ordered_body", report["missing"])

    def test_invalid_calibration_is_rejected(self):
        """Recorte fora da imagem ou células não quadradas precisam de nova calibração."""
        rgb = np.zeros((40, 40, 3), dtype=np.uint8)
        for rect in ((-1, 0, 40, 40), (0, 0, 41, 40), (0, 0, 40, 20)):
            with self.subTest(rect=rect), self.assertRaises(ValueError):
                inspect_arena(rgb, rect, Board(4, 4))


if __name__ == "__main__":
    unittest.main()
