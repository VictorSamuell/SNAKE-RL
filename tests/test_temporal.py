"""Casos temporais com pixels conhecidos e reprodução das capturas reais."""

import json
from pathlib import Path
import unittest

import numpy as np

from snake_rl.boards import Board
from snake_rl.observation import encode_observation
from snake_rl.temporal import TemporalVision, replay_images
from snake_rl.tracking import TrackingLost


def draw_state(body, food=(5, 5), direction=1):
    """Gera uma fixture sintética em 6×6, com olhos orientados e corpo conhecido."""
    cell = 40
    rgb = np.full((240, 240, 3), [170, 210, 70], dtype=np.uint8)
    for x, y in body:
        rgb[y*cell+2:(y+1)*cell-2, x*cell+2:(x+1)*cell-2] = [60, 110, 240]
    if food is not None:
        x, y = food
        rgb[y*cell+3:(y+1)*cell-3, x*cell+3:(x+1)*cell-3] = [235, 60, 20]
    forward = np.asarray(((0, -1), (1, 0), (0, 1), (-1, 0))[direction])
    side = np.asarray((-forward[1], forward[0]))
    center = (np.asarray(body[0])+.5)*cell
    yy, xx = np.indices(rgb.shape[:2])
    for sign in (-1, 1):
        cx, cy = center+sign*.27*cell*side
        rgb[(xx-cx)**2+(yy-cy)**2 < (.14*cell)**2] = [250, 250, 250]
        px, py = np.asarray((cx, cy))+.08*cell*forward
        rgb[(xx-px)**2+(yy-py)**2 < (.055*cell)**2] = [30, 60, 150]
    return rgb


class TemporalTests(unittest.TestCase):
    """Verifica espera sem vetor antigo, reconstrução e falhas de sincronização."""

    def setUp(self):
        """Começa cada teste com corpo conhecido, sem movimentos nem comida ingerida."""
        self.body = [(3, 2), (2, 2), (1, 2)]
        self.board = Board(6, 6)
        self.reader = TemporalVision(self.board, (0, 0, 240, 240))
        self.first = draw_state(self.body)
        self.reader.initialize(self.first, timestamp=0, score=0, ordered_body=self.body)

    def test_wait_then_one_move_and_duplicate(self):
        """Vários quadros parciais contam como um passo; repetição não pede decisão."""
        for timestamp, shift in ((.05, 12), (.10, 25), (.15, 36)):
            image = self.first.copy()
            image[80:120] = np.roll(image[80:120], shift, axis=1)
            report = self.reader.observe(image, timestamp=timestamp, score=0)
            self.assertEqual(report["status"], "interpolating")
            self.assertFalse(report["decision_due"])
            with self.assertRaises(TrackingLost):
                self.reader.observation()
        body = [(4, 2), (3, 2), (2, 2)]
        image = draw_state(body)
        report = self.reader.observe(image, timestamp=.20, score=0)
        self.assertEqual(report["moves"], 1)
        self.assertTrue(report["decision_due"])
        np.testing.assert_array_equal(self.reader.observation(),
                                      encode_observation(self.board, body, (5, 5), 1, 1))
        duplicate = self.reader.observe(image, timestamp=.25, score=0)
        self.assertEqual(duplicate["status"], "duplicate_frame")
        self.assertFalse(duplicate["decision_due"])

    def test_turn_growth_and_observation_match(self):
        """Crescer numa curva conserva a cauda e produz o vetor esperado pelo treino."""
        self.reader.initialize(draw_state(self.body, food=(3, 3)), timestamp=0, score=0,
                               ordered_body=self.body)
        grown = [(3, 3), *self.body]
        report = self.reader.observe(draw_state(grown, direction=2), timestamp=.1, score=1)
        self.assertEqual(report["body_hypothesis"], [list(p) for p in grown])
        np.testing.assert_array_equal(self.reader.observation(),
                                      encode_observation(self.board, grown, (5, 5), 2, 0))

    def test_all_directions(self):
        """Calibração inicial e movimento devem funcionar nas quatro orientações."""
        body, food = list(self.body), (5, 5)
        for rotation in range(4):
            direction = (1-rotation)%4
            vector = ((0, -1), (1, 0), (0, 1), (-1, 0))[direction]
            next_body = [(body[0][0]+vector[0], body[0][1]+vector[1]), *body[:-1]]
            reader = TemporalVision(self.board, (0, 0, 240, 240))
            # Desenha novamente para evitar que a rotação de pixels acrescente viés de um pixel.
            reader.initialize(draw_state(body, food, direction), timestamp=0, score=0, ordered_body=body)
            report = reader.observe(draw_state(next_body, food, direction), timestamp=.1, score=0)
            self.assertEqual(report["moves"], 1)
            body = [(y, 5-x) for x, y in body]
            food = (food[1], 5-food[0])

    def test_pixels_must_support_predicted_body(self):
        """Conhecer a regra de movimento não autoriza preencher um segmento ausente."""
        image = draw_state([(4, 2), (3, 2), (2, 2)])
        image[80:120, 80:120] = [170, 210, 70]
        with self.assertRaisesRegex(TrackingLost, "missing_visual_body_support"):
            self.reader.observe(image, timestamp=.1, score=0)
        with self.assertRaises(TrackingLost):
            self.reader.observation()

    def test_extra_body_pixels_and_score_mismatch_block(self):
        """Desenho estranho e crescimento sem placar não são aceitos por previsão."""
        image = draw_state([(4, 2), (3, 2), (2, 2)])
        image[0:40, 0:40] = [60, 110, 240]
        with self.assertRaisesRegex(TrackingLost, "unexplained_blue_pixels"):
            self.reader.observe(image, timestamp=.1, score=0)
        self.reader.initialize(self.first, timestamp=0, score=0, ordered_body=self.body)
        with self.assertRaisesRegex(TrackingLost, "score_growth_mismatch"):
            self.reader.observe(draw_state([(4, 2), (3, 2), (2, 2)]), timestamp=.1, score=1)

    def test_gaps_jumps_and_occlusions_require_reinitialization(self):
        """Retomar capturas após uma falha não reativa o estado por conta própria."""
        for kind in ("gap", "jump", "occlusion", "clock"):
            with self.subTest(kind=kind):
                self.reader.initialize(self.first, timestamp=0, score=0, ordered_body=self.body)
                image = draw_state([(5, 2), (4, 2), (3, 2)]) if kind == "jump" else self.first
                timestamp = .3 if kind == "gap" else (0 if kind == "clock" else .1)
                with self.assertRaises(TrackingLost):
                    self.reader.observe(image, timestamp=timestamp, score=0, clear=kind != "occlusion")
                with self.assertRaisesRegex(TrackingLost, "explicit_reinitialization_required"):
                    self.reader.observe(self.first, timestamp=.4, score=0)

    def test_pending_frames_do_not_refresh_confirmation_deadline(self):
        """Receber imagens frequentes não permite ficar indefinidamente entre casas."""
        image = self.first.copy()
        image[80:120] = np.roll(image[80:120], 20, axis=1)
        for timestamp in (.1, .2, .3):
            self.assertEqual(self.reader.observe(image, timestamp=timestamp, score=0)["status"],
                             "interpolating")
        with self.assertRaisesRegex(TrackingLost, "pending_movement_timeout"):
            self.reader.observe(image, timestamp=.4, score=0)

    def test_invalid_initial_calibration_is_rejected(self):
        """Não aceita cabeça inicial em outra célula nem tempo limite inválido."""
        with self.assertRaises(TrackingLost):
            self.reader.initialize(self.first, timestamp=0, score=0,
                                   ordered_body=[(4, 2), (3, 2), (2, 2)])
        for value in (0, -1, float("nan")):
            with self.assertRaises(ValueError):
                TemporalVision(self.board, (0, 0, 240, 240), max_capture_gap=value)

    def test_old_image_cannot_end_pending_motion(self):
        """Um quadro antigo com timestamp novo não pode simular o fim da interpolação."""
        image = self.first.copy()
        image[80:120] = np.roll(image[80:120], 20, axis=1)
        self.reader.observe(image, timestamp=.1, score=0)
        with self.assertRaisesRegex(TrackingLost, "head_motion_regressed"):
            self.reader.observe(self.first, timestamp=.2, score=0)
        with self.assertRaises(TrackingLost):
            self.reader.observation()

    def test_real_images_replay_one_conditional_move(self):
        """A fixture real confirma um passo sob a hipótese inicial, sem controle online."""
        root = Path(__file__).resolve().parents[1]
        document = json.loads((root/"examples/google-temporal.json").read_text(encoding="utf-8"))
        report = replay_images(document, root/"examples")
        self.assertFalse(report["blocked"])
        self.assertEqual(report["processed_frames"], 9)
        self.assertEqual(sum(e["decision_due"] for e in report["events"]), 1)
        self.assertEqual(report["events"][-1]["body_hypothesis"], [[4, 7], [3, 7], [2, 7]])
        self.assertFalse(report["events"][-1]["observation_available"])
        self.assertTrue(all(not e["ready_for_online_control"] for e in report["events"]))
        # A mesma imagem com um intervalo excessivo deve parar o replay no erro.
        document["frames"][1]["timestamp"] = 1
        blocked = replay_images(document, root/"examples")
        self.assertTrue(blocked["blocked"])
        self.assertEqual(blocked["processed_frames"], 2)


if __name__ == "__main__":
    unittest.main()
