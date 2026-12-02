"""Regressão do piloto com prints reais e transporte sem navegador nos testes."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from snake_rl.browser import run_session
from snake_rl.live import VisualPilot
from snake_rl.scoreboard import calibrate_profile, read_score


class LiveTests(unittest.TestCase):
    """Distingue a evidência da partida original dos testes após a calibração."""

    @classmethod
    def setUpClass(cls):
        """Carrega a sequência original, sem fabricar imagens do jogo."""
        cls.root = Path(__file__).resolve().parents[1]
        cls.base = cls.root/"docs/images/google/live-bfs-01"
        cls.config = json.loads((cls.base/"config.json").read_text(encoding="utf-8"))
        cls.profile = json.loads((cls.root/"calibrations/google-score-01.json").read_text(encoding="utf-8"))
        cls.frames = json.loads((cls.base/"capture.json").read_text(encoding="utf-8"))["frames"]
        cls.arrays = []
        for frame in cls.frames:
            with Image.open(cls.base/frame["image"]) as screenshot:
                cls.arrays.append(np.asarray(screenshot.convert("RGB")))

    def test_historical_unknown_digit_stops_before_any_new_action(self):
        """O perfil histórico continua recusando dois, mesmo com outra política de curvas."""
        pilot = VisualPilot(self.config, self.profile)
        self.assertEqual(pilot.process(self.arrays[0], 0)["key"], "ArrowRight")
        old_body = pilot.body
        event = pilot.process(self.arrays[-1], .1)
        self.assertEqual(event["reason"], "score_unreadable")
        self.assertEqual(pilot.body, old_body)
        self.assertEqual(event["key"], "Escape")
        self.assertIsNone(pilot.process(self.arrays[0], 3)["key"])

    def test_new_digit_calibration_is_reproducible(self):
        """O novo dois é calibração explícita, não uma avaliação independente de OCR."""
        labels = json.loads((self.root/"examples/google-score-labels-012.json").read_text(encoding="utf-8"))
        profile = json.loads((self.root/"calibrations/google-score-012.json").read_text(encoding="utf-8"))
        self.assertEqual(calibrate_profile(labels, self.root/"examples"), profile)
        self.assertEqual(read_score(self.arrays[-1], profile, max_score=87)["value"], 2)
        pilot = VisualPilot(self.config, profile)
        pilot.process(self.arrays[0], 0)
        # Estado registrado no quadro 24. A política nova não precisa reproduzir
        # as teclas antigas; este teste isola a transição visual de crescimento.
        pilot.body = ((5, 6), (6, 6), (7, 6), (7, 5))
        pilot.score, pilot.moves = 1, 10
        pilot.direction = pilot.last_command = 3
        pilot.food = (4, 6)
        event = pilot.process(self.arrays[-1], .1)
        self.assertEqual(event["position_source"], "score_and_unique_path_to_known_food")
        self.assertEqual(pilot.body[0], (4, 6))
        self.assertEqual(pilot.score, 2)
        self.assertEqual(len(pilot.body), 5)

    def test_food_is_read_while_a_turn_is_pending(self):
        """Confirmar direção não deve atrasar a leitura de uma fruta recém-nascida."""
        pilot = VisualPilot(self.config, self.profile)
        pilot.process(self.arrays[0], 0)
        pilot.last_command, pilot.food = 2, None
        with patch("snake_rl.live.inspect_arena", return_value={"food_candidates": [[7, 7]]}):
            event = pilot.process(self.arrays[0], .1)
        self.assertEqual(event["status"], "waiting_for_turn")
        self.assertEqual(pilot.food, (7, 7))
        self.assertEqual(pilot.body[0], (3, 4))

    def test_impossible_growth_is_rejected_without_mutating_body(self):
        """Um incremento não autoriza inventar uma rota longa até uma fruta distante."""
        pilot = VisualPilot(self.config, self.profile)
        pilot.process(self.arrays[0], 0)
        old_body = pilot.body
        with patch("snake_rl.live.read_score", return_value={"accepted": True, "value": 1}):
            event = pilot.process(self.arrays[0], .1)
        self.assertEqual(event["reason"], "ambiguous_growth_path")
        self.assertEqual(pilot.body, old_body)
        self.assertEqual(pilot.score, 0)

    def test_late_or_nonmonotonic_capture_stops(self):
        """Uma captura perdida não pode virar tecla baseada no último estado conhecido."""
        for timestamp in (.5, .1, float("nan")):
            pilot = VisualPilot(self.config, self.profile)
            pilot.process(self.arrays[0], 0)
            pilot.process(self.arrays[1], .1)
            self.assertEqual(pilot.process(self.arrays[1], timestamp)["reason"], "capture_gap")

    def test_missing_food_has_bounded_wait(self):
        """Animação de nascimento da maçã pode atrasar; ausência permanente encerra."""
        pilot = VisualPilot(self.config, self.profile)
        pilot.process(self.arrays[0], 0)
        with patch("snake_rl.live.inspect_arena", return_value={"food_candidates": []}):
            for timestamp in (.1, .2, .3, .4, .5, .6):
                result = pilot.process(self.arrays[1], timestamp)
                self.assertEqual(result["status"], "waiting_for_food")
            self.assertEqual(pilot.process(self.arrays[1], .7)["reason"], "food_unavailable")

    def test_invalid_configuration_is_rejected(self):
        """Configuração errada falha antes de iniciar o transporte."""
        for field, value in (("speed", "fast"), ("max_gap", -1),
                             ("min_turn_interval", float("nan")),
                             ("min_turn_progress", -1), ("position_lead", .8),
                             ("moving_offset", "invalid"), ("moving_offset", float("nan")),
                             ("max_recovery_steps", 7), ("agent", "dqn"),
                             ("initial_body", [[0, 0], [0, 0], [0, 1]])):
            config = copy.deepcopy(self.config)
            config[field] = value
            with self.assertRaises(ValueError):
                VisualPilot(config, self.profile)

    def test_transport_saves_original_frames_and_acknowledged_keys(self):
        """O cliente usa a política e salva cada imagem sem depender de Playwright."""
        payloads = iter((self.base/f["image"]).read_bytes() for f in self.frames)
        keys, tick = [], [0]

        def clock():
            """Relógio controlado torna o contrato do transporte determinístico."""
            tick[0] += .001
            return tick[0]

        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)/"run"
            report = run_session(lambda: next(payloads), keys.append, self.config,
                                 self.profile, out, clock=clock)
            self.assertEqual(report["reason"], "score_unreadable")
            self.assertEqual(report["frames"], 27)
            self.assertEqual((out/"00026.jpg").read_bytes(), (self.base/"00026.jpg").read_bytes())
            events = [json.loads(line) for line in (out/"events.jsonl").read_text().splitlines()]
            self.assertTrue(all(e["key_sent"] for e in events if e["key"]))
            self.assertEqual(keys[-1], "Escape")
            with self.assertRaises(FileExistsError):
                run_session(lambda: b"", keys.append, self.config, self.profile, out)

    def test_sparse_archive_keeps_actions_score_changes_and_stop(self):
        """Economizar disco não pode remover a evidência das decisões ou da falha."""
        payloads = iter((self.base/f["image"]).read_bytes() for f in self.frames)
        tick = [0]

        def clock():
            """Avança sem depender da carga do computador durante o teste."""
            tick[0] += .001
            return tick[0]

        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)/"sparse"
            report = run_session(lambda: next(payloads), lambda key: None, self.config,
                                 self.profile, out, clock=clock, save_every=100)
            events = [json.loads(line) for line in (out/"events.jsonl").read_text().splitlines()]
            previous = None
            for event in events:
                if event.get("key") or event.get("score") != previous or event["status"] == "stopped":
                    self.assertTrue((out/event["image"]).is_file())
                previous = event.get("score")
            self.assertTrue(any(e["image"] is None for e in events))
            self.assertEqual(report["saved_images"], len(list(out.glob("*.jpg"))))
            self.assertEqual(report["reason"], "score_unreadable")
            self.assertTrue((out/report["last_image"]).is_file())
            self.assertEqual(report["frames"], 27)

    def test_transport_error_and_duration_always_stop(self):
        """Erros e limite de tempo finalizam sem deixar a fila de controle ativa."""
        keys = []
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)/"broken"
            with self.assertRaises(OSError):
                run_session(lambda: b"not an image", keys.append, self.config, self.profile, out)
            self.assertEqual(json.loads((out/"summary.json").read_text())["reason"], "transport_error")
            self.assertEqual(keys, ["Escape"])
            ticks = iter([0, 2])
            report = run_session(lambda: b"", keys.append, self.config, self.profile,
                                 Path(directory)/"limit", seconds=1, clock=lambda: next(ticks))
            self.assertEqual(report["reason"], "duration_limit")
            self.assertEqual(report["frames"], 0)


if __name__ == "__main__":
    unittest.main()
