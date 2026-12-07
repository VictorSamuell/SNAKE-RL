"""Contratos do fluxo de imagens, sem abrir um navegador nos testes unitários."""

import base64
import unittest
from unittest.mock import Mock, patch

from snake_rl.browser import StreamingCapture


class StreamingCaptureTests(unittest.TestCase):
    """Frames atrasados não podem se acumular nem ser consumidos duas vezes."""

    def setUp(self):
        """O transporte falso entrega os mesmos eventos públicos do Chromium."""
        self.page = Mock()
        self.client = self.page.context.new_cdp_session.return_value
        self.stream = StreamingCapture(self.page, 1105, 893)
        self.receive = self.client.on.call_args.args[1]

    def frame(self, number, stamp):
        """Entrega bytes identificáveis, com timestamp e confirmação independentes."""
        self.receive({"data": base64.b64encode(str(number).encode()).decode(),
                      "metadata": {"timestamp": stamp}, "sessionId": number})

    def test_only_latest_frame_is_returned_and_every_frame_is_acknowledged(self):
        """Uma rajada não faz o piloto reproduzir imagens antigas em sequência."""
        self.frame(1, 100)
        self.frame(2, 101)
        self.assertEqual(self.stream(), b"2")
        self.frame(3, 102)
        with patch("snake_rl.browser.time.time", return_value=101.25):
            details = self.stream.details()
        self.assertEqual(details["sequence"], 2)
        self.assertEqual(details["render_age_seconds"], .25)
        self.assertEqual(details["render_timestamp"], 101)
        self.assertEqual(self.stream(), b"3")
        acks = [call.args[1]["sessionId"] for call in self.client.send.call_args_list
                if call.args[0] == "Page.screencastFrameAck"]
        self.assertEqual(acks, [1, 2, 3])

    def test_a_consumed_frame_is_not_reused_when_stream_stalls(self):
        """Um compositor parado termina por timeout, em vez de fingir progresso."""
        self.frame(1, 100)
        self.stream()
        with patch("snake_rl.browser.time.monotonic", side_effect=[0, 2]):
            with self.assertRaises(TimeoutError):
                self.stream()

    def test_missing_or_invalid_timestamp_is_rejected(self):
        """Sem idade confiável, a imagem não pode autorizar uma tecla."""
        for stamp in (None, "100", float("nan"), float("inf")):
            self.frame(1, stamp)
            self.stream()
            with self.assertRaises(ValueError):
                self.stream.details()

    def test_close_stops_stream_and_detaches_transport(self):
        """O fluxo não continua capturando depois que a sessão termina."""
        self.stream.close()
        self.client.remove_listener.assert_called_once()
        self.client.send.assert_called_with("Page.stopScreencast")
        self.client.detach.assert_called_once()


if __name__ == "__main__":
    unittest.main()
