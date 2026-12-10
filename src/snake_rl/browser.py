"""Cliente executável do piloto: captura pixels, consulta a política e envia setas.

O navegador é uma sessão nova, sem perfil pessoal. A arena pode ser preparada
pelo menu; nenhuma leitura de variáveis internas do jogo é necessária.
"""

import argparse
import base64
from datetime import datetime, timezone
from io import BytesIO
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import platform
import time

import numpy as np

from snake_rl.live import VisualPilot


def run_session(capture, press, config, profile, out, *, seconds=60, clock=time.monotonic,
                save_every=1, observation_clock=None, progress=None, capture_details=None, policy=None):
    """Executa um transporte injetável e guarda evidência, inclusive das interrupções.

    capture retorna bytes de JPEG/PNG; press recebe uma tecla. Testes usam um
    transporte falso, enquanto o comando usa o teclado da própria página.
    """
    from PIL import Image

    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Duracao precisa ser positiva e finita.")
    if type(save_every) is not int or save_every < 1:
        raise ValueError("Intervalo entre imagens precisa ser um inteiro positivo.")
    mode = config.get("clock_mode", "realtime")
    if mode not in ("realtime", "stepped") or (mode == "stepped") != (observation_clock is not None):
        raise ValueError("Modo de relogio e fonte do tempo de observacao precisam corresponder.")
    pilot = VisualPilot(config, profile, policy=policy)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (("config", config), ("score-profile", profile)):
        (out/f"{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    # Os resultados podem ser auditados mesmo depois de alterações no checkout.
    runtime = {"python": platform.python_version(),
               "versions": {name: version(name) for name in ("numpy", "pillow")},
               "source_sha256": {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                 for name in ("browser.py", "live.py", "vision.py", "scoreboard.py", "planner.py", "core.py",
                                              "observation.py", "google_dqn.py", "cli.py")}}
    (out/"runtime.json").write_text(json.dumps(runtime, indent=2), encoding="utf-8")
    start, frame = clock(), 0
    elapsed, observed_at, previous_score, commands, saved = 0.0, 0.0, None, 0, 0
    last_payload, last_image, last_saved = None, None, False
    summary = {"status": "stopped", "reason": "duration_limit", "frames": 0}
    try:
        with (out/"events.jsonl").open("x", encoding="utf-8") as log:
            while clock()-start < seconds:
                capture_start = clock()
                payload = capture()
                capture_end = clock()
                details = capture_details() if capture_details is not None else {}
                frame_age = details.get("render_age_seconds", 0.0)
                if not math.isfinite(frame_age) or frame_age < 0:
                    raise ValueError("Idade do frame invalida.")
                elapsed = capture_end-start
                with Image.open(BytesIO(payload)) as screenshot:
                    rgb = np.asarray(screenshot.convert("RGB"))
                    extension = ".png" if screenshot.format == "PNG" else ".jpg"
                image_name = f"{frame:05}{extension}"
                observed_at = observation_clock() if observation_clock is not None else capture_end-start-frame_age
                result = pilot.process(rgb, observed_at)
                # O screencast informa quando a imagem foi renderizada. Esperar
                # pelo próximo quadro não torna esse quadro novo uma decisão velha.
                # Sem timestamp do compositor, usamos todo o custo da captura.
                decision_age = (clock()-capture_end+frame_age if capture_details is not None
                                else clock()-capture_start)
                if (observation_clock is None and decision_age > pilot.max_gap
                        and result.get("key") != "Escape"):
                    result = pilot.stop("stale_decision")
                # Amostra as duplicatas, mas preserva toda tecla, mudança de
                # placar e parada. A leitura continua acontecendo em cada frame.
                keep = (frame % save_every == 0 or bool(result.get("key"))
                        or result.get("score") != previous_score or result["status"] == "stopped")
                last_payload, last_image, last_saved = payload, image_name, False
                previous_score = result.get("score")
                event = {**result, "frame": frame, "image": image_name if keep else None,
                         "capture_details": details,
                         "observation_time": observed_at,
                         "capture_start": capture_start-start,
                         "capture_end": capture_end-start, "key_sent": False}
                try:
                    if result.get("key"):
                        press(result["key"])
                        event["key_sent"] = True
                        event["key_end"] = clock()-start
                        commands += int(result["key"] != "Escape")
                finally:
                    # Mesmo uma falha do teclado deixa a decisão e a captura auditáveis.
                    # Arquivar depois da tecla tira a escrita em disco do caminho
                    # crítico da curva, sem perder o print anterior ao comando.
                    if keep:
                        (out/image_name).write_bytes(payload)
                        saved += 1
                        last_saved = True
                    log.write(json.dumps(event, allow_nan=False)+"\n")
                    log.flush()
                frame += 1
                if progress is not None:
                    progress(result)
                summary = {"status": "stopped", "reason": "duration_limit",
                           "frames": frame, "last_confirmed_score": pilot.score,
                           "moves_hypothesis": pilot.moves}
                if result["status"] == "stopped":
                    summary["reason"] = result["reason"]
                    if result["reason"] == "board_filled":
                        summary["status"] = "completed"
                    break
    except KeyboardInterrupt:
        summary.update(reason="user_interrupt", frames=frame)
    except Exception as error:
        summary.update(reason="transport_error", detail=str(error), frames=frame)
        raise
    finally:
        # Conserva também o último print ao atingir prazo ou interromper o transporte.
        if last_payload is not None and not last_saved:
            (out/last_image).write_bytes(last_payload)
            saved += 1
        summary.update(elapsed_seconds=elapsed, commands_sent=commands,
                       saved_images=saved, last_image=last_image, save_every=save_every,
                       agent=pilot.agent, last_confirmed_score=pilot.score,
                       moves_hypothesis=pilot.moves, clock_mode=config.get("clock_mode", "realtime"),
                       observation_elapsed_seconds=observed_at)
        try:
            press("Escape")
        except Exception:
            # Fechar a janela já encerra o transporte; ainda salvamos o resumo.
            pass
        (out/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


class SteppedCapture:
    """Avança só o relógio de teste do navegador; mantém captura e teclas normais.

    Não lê o estado do jogo. O tempo virtual registrado não é tempo real e os
    resultados deste transporte devem ser identificados separadamente.
    """

    def __init__(self, page, milliseconds):
        """A página precisa estar com page.clock instalado e pausado antes do uso."""
        self.page, self.milliseconds = page, milliseconds
        self.seconds, self.first = 0.0, True

    def __call__(self):
        """O primeiro print é parado; depois executa todos os timers do intervalo."""
        if not self.first:
            self.page.clock.run_for(self.milliseconds)
            self.seconds += self.milliseconds/1000
        self.first = False
        return self.page.screenshot(type="jpeg", quality=80, full_page=False)


class StreamingCapture:
    """Recebe JPEGs do compositor do Chromium, descartando frames ultrapassados.

    O screencast transporta a imagem renderizada, não variáveis privadas do
    jogo. A confirmação rápida de cada frame evita acumular imagens antigas.
    """

    def __init__(self, page, width, height):
        """Inicia o fluxo na resolução calibrada; guarda apenas o quadro mais novo."""
        self.page = page
        self.client = page.context.new_cdp_session(page)
        self.latest = None
        self.sequence, self.consumed = 0, -1
        self.last_metadata = {}
        self.client.on("Page.screencastFrame", self._receive)
        self.client.send("Page.startScreencast", {"format": "jpeg", "quality": 80,
                         "maxWidth": width, "maxHeight": height, "everyNthFrame": 1})

    def _receive(self, event):
        """Publica imagem/metadados juntos e libera o próximo quadro no navegador."""
        self.latest = (event["data"], event["metadata"])
        self.sequence += 1
        self.client.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})

    def __call__(self):
        """Drena os eventos pendentes antes de escolher o quadro mais recente."""
        deadline = time.monotonic()+1
        while True:
            self.page.wait_for_timeout(1)
            if self.latest is not None and self.sequence != self.consumed:
                data, metadata = self.latest
                self.consumed = self.sequence
                self.last_metadata = dict(metadata)
                return base64.b64decode(data)
            if time.monotonic() >= deadline:
                raise TimeoutError("O fluxo do navegador ficou um segundo sem frame novo.")

    def details(self):
        """Mede a idade da imagem pelo timestamp do compositor, não pela chegada."""
        stamp = self.last_metadata.get("timestamp")
        if not isinstance(stamp, (int, float)) or not math.isfinite(stamp):
            raise ValueError("Frame do screencast sem timestamp valido.")
        return {"backend": "screencast", "render_timestamp": stamp,
                "render_age_seconds": max(0.0, time.time()-stamp),
                "sequence": self.consumed}

    def close(self):
        """Encerra o fluxo antes de fechar a janela dedicada."""
        self.client.remove_listener("Page.screencastFrame", self._receive)
        self.client.send("Page.stopScreencast")
        self.client.detach()


def main():
    """Abre uma janela dedicada e prepara a partida pelo menu, ou aguarda o usuário."""
    parser = argparse.ArgumentParser(description="Google Snake: piloto visual experimental")
    parser.add_argument("--config", type=Path, default=Path("examples/google-small-live.json"))
    parser.add_argument("--score-profile", type=Path, default=Path("calibrations/google-score-all.json"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seconds", type=float, default=600,
                        help="Limite de tempo real da sessão (padrão: 600 segundos)")
    parser.add_argument("--agent", choices=("bfs", "cycle", "dqn"), default="cycle")
    parser.add_argument("--model", type=Path,
                        help="Arquivo .zip treinado para google-small (10x9), obrigatório com --agent dqn")
    parser.add_argument("--clock-mode", choices=("realtime", "stepped"), default="stepped",
                        help="stepped pausa o relógio do jogo entre capturas; não é tempo real")
    parser.add_argument("--capture-backend", choices=("auto", "screenshot", "screencast"), default="auto",
                        help="auto usa fluxo contínuo em tempo real e prints no modo assistido")
    parser.add_argument("--frame-ms", type=int, default=64,
                        help="Intervalo virtual do modo stepped (16 a 80 ms)")
    parser.add_argument("--save-every", type=int, default=10,
                        help="Guarda um print a cada N frames, além de teclas, placar e parada")
    parser.add_argument("--auto-setup", action="store_true",
                        help="Configura mapa pequeno/tartaruga no layout calibrado e inicia")
    args = parser.parse_args()
    if (args.agent == "dqn") != (args.model is not None):
        parser.error("Use --agent dqn junto de --model; outros agentes nao recebem modelo.")
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds precisa ser positivo e finito")
    if args.save_every < 1:
        parser.error("--save-every precisa ser positivo")
    if not 16 <= args.frame_ms <= 80:
        parser.error("--frame-ms precisa estar entre 16 e 80")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        parser.error('Instale: python -m pip install -e ".[browser-control]"; '
                     'depois: python -m playwright install chromium')
    config = json.loads(args.config.read_text(encoding="utf-8"))
    config["agent"] = args.agent
    config["clock_mode"] = args.clock_mode
    backend = args.capture_backend
    if backend == "auto":
        backend = "screencast" if args.clock_mode == "realtime" else "screenshot"
    if args.clock_mode == "stepped" and backend == "screencast":
        parser.error("O modo assistido usa screenshot; screencast exige realtime.")
    config["capture_backend"] = backend
    if backend == "screencast":
        config["moving_offset"] = -.8
        config["position_lead"] = .05
    if args.clock_mode == "stepped":
        config["position_lead"] = 0.0
        config["moving_offset"] = -.8
        config["frame_ms"] = args.frame_ms
    profile = json.loads(args.score_profile.read_text(encoding="utf-8"))
    policy = None
    if args.agent == "dqn":
        from snake_rl.google_dqn import load_google_policy
        try:
            policy, config["model"] = load_google_policy(args.model)
        except (ValueError, OSError) as error:
            parser.error(str(error))
    VisualPilot(config, profile, policy=policy)  # Valida antes de abrir uma janela.
    out = args.out or Path("runs/google")/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if out.exists():
        parser.error(f"Pasta de resultados ja existe: {out}")
    width, height = config["viewport"]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        stream = None
        try:
            page = browser.new_page(viewport={"width": width, "height": height},
                                    device_scale_factor=1, locale="pt-BR")
            if args.clock_mode == "stepped":
                page.clock.install(time=datetime(2026, 1, 1, tzinfo=timezone.utc))
            page.goto("https://www.google.com/fbx?fbx=snake_arcade")
            page.set_default_timeout(3000)
            if args.auto_setup:
                # Coordenadas do menu observadas no viewport calibrado. Nenhuma
                # variável privada do jogo é usada; o piloto valida o início por pixels.
                page.get_by_role("button", name="Configurações", exact=True).click()
                page.mouse.click(633, 358)  # Tartaruga, na linha de velocidade.
                page.mouse.click(593, 398)  # Mapa pequeno, na linha de tamanho.
                if config.get("appearance") == "pixel":
                    page.mouse.click(593, 521)  # Aparência pixel: olhos sem piscadas longas.
                page.get_by_role("button", name="Jogar", exact=True).click()
                page.get_by_role("button", name="Jogar", exact=True).wait_for(state="hidden")
            else:
                print("Configure: uma maca, paredes, mapa pequeno, velocidade tartaruga, "
                      f"aparencia {config.get('appearance', 'padrao')}.")
                print("Clique Jogar e deixe a cobra parada, sem apertar setas. Nao use reproducao automatica.")
                input("Volte ao terminal e pressione Enter para iniciar (Ctrl+C cancela): ")
            print(f"Piloto {args.agent} iniciado. Ctrl+C encerra. Registros: {out}", flush=True)
            capture = lambda: page.screenshot(type="jpeg", quality=80, full_page=False)
            observation_clock = None
            capture_details = None
            if backend == "screencast":
                stream = StreamingCapture(page, width, height)
                capture, capture_details = stream, stream.details
            if args.clock_mode == "stepped":
                page.clock.pause_at(datetime(2026, 1, 2, tzinfo=timezone.utc))
                capture = SteppedCapture(page, args.frame_ms)
                observation_clock = lambda: capture.seconds
                print("Modo quadro a quadro: relógio do jogo controlado pelo cliente.", flush=True)
            last_reported = [-5]

            def show_progress(result):
                """Informa progresso sem imprimir milhares de frames duplicados."""
                score = result.get("score", 0)
                if score >= last_reported[0]+5 or result["status"] == "stopped":
                    print(f"Frutas: {score}/87 | {result.get('reason', result['status'])}", flush=True)
                    last_reported[0] = score

            summary = run_session(
                capture,
                page.keyboard.press, config, profile, out, seconds=args.seconds,
                save_every=args.save_every, observation_clock=observation_clock,
                progress=show_progress, capture_details=capture_details, policy=policy)
            print(json.dumps(summary, indent=2))
            print(f"Capturas, decisoes e resumo: {out.resolve()}")
        finally:
            # Escape depende do jogo; fechar a janela própria garante o fim da sessão.
            try:
                if stream is not None:
                    stream.close()
            finally:
                browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
