"""Contratos distintos de tempo real e observação em página pausada."""

import json
from pathlib import Path
import tempfile
import unittest

from snake_rl.browser import run_session


class BrowserClockTests(unittest.TestCase):
    """Uma pausa de processamento só é segura quando o jogo também está pausado."""

    def setUp(self):
        """Usa a captura inicial do Google e o perfil completo de dígitos."""
        root = Path(__file__).resolve().parents[1]
        self.payload = (root/"docs/images/google/control-regressions/start.jpg").read_bytes()
        self.config = json.loads((root/"examples/google-small-live.json").read_text())
        self.profile = json.loads((root/"calibrations/google-score-all.json").read_text())

    def test_slow_capture_stops_realtime_but_not_paused_game(self):
        """600 ms na captura não envelhecem o jogo que só avançou 64 ms virtuais."""
        for mode in ("realtime", "stepped"):
            wall, virtual, count, keys = [0.0], [0.0], [0], []

            def capture():
                """Simula o custo do transporte sem esperar de verdade no teste."""
                wall[0] += .6
                virtual[0] = count[0]*.064
                count[0] += 1
                return self.payload

            with tempfile.TemporaryDirectory() as directory:
                out = Path(directory)/"trial"
                config = {**self.config, "clock_mode": mode}
                report = run_session(capture, keys.append, config, self.profile, out,
                                     seconds=1, clock=lambda: wall[0],
                                     observation_clock=(lambda: virtual[0]) if mode == "stepped" else None)
                events = [json.loads(line) for line in (out/"events.jsonl").read_text().splitlines()]
                self.assertEqual(report["clock_mode"], mode)
                self.assertTrue((out/"runtime.json").is_file())
                if mode == "realtime":
                    self.assertEqual(report["reason"], "stale_decision")
                    self.assertNotIn("ArrowRight", keys)
                else:
                    self.assertEqual(report["reason"], "duration_limit")
                    self.assertEqual([e["observation_time"] for e in events], [0, .064])
                    self.assertEqual(report["observation_elapsed_seconds"], .064)
                    self.assertEqual(report["frames"], 2)
                    self.assertEqual(keys[0], "ArrowRight")

    def test_mode_cannot_hide_a_different_clock_source(self):
        """Não permite rotular um teste pausado como uma execução em tempo real."""
        with tempfile.TemporaryDirectory() as directory:
            for mode, observer in (("stepped", None), ("realtime", lambda: 0)):
                with self.assertRaises(ValueError):
                    run_session(lambda: self.payload, lambda key: None,
                                {**self.config, "clock_mode": mode}, self.profile,
                                Path(directory)/mode, observation_clock=observer)

    def test_render_age_distinguishes_old_frame_from_wait_for_new_frame(self):
        """Uma resposta rápida pode trazer pixels antigos; uma espera pode trazer novos."""
        for capture_delay, age, expected in ((.01, .6, "stale_decision"),
                                            (.6, .01, "duration_limit")):
            wall, keys = [0.0], []

            def capture():
                """Separa o tempo de transporte da idade real dos pixels."""
                wall[0] += capture_delay
                return self.payload

            with tempfile.TemporaryDirectory() as directory:
                result = run_session(capture, keys.append, self.config, self.profile,
                                     Path(directory)/"trial", seconds=capture_delay/2,
                                     clock=lambda: wall[0],
                                     capture_details=lambda: {"render_age_seconds": age})
                self.assertEqual(result["reason"], expected)
                self.assertEqual("ArrowRight" in keys, expected == "duration_limit")


if __name__ == "__main__":
    unittest.main()
