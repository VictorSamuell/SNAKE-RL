"""Cliente executável do piloto: captura pixels, consulta a política e envia setas.

O navegador é uma sessão nova, sem perfil pessoal. O usuário configura a arena
antes do início; nenhuma leitura de variáveis internas do jogo é necessária.
"""

import argparse
from datetime import datetime
from io import BytesIO
import json
import math
from pathlib import Path
import time

import numpy as np

from snake_rl.live import VisualPilot


def run_session(capture, press, config, profile, out, *, seconds=60, clock=time.monotonic):
    """Executa um transporte injetável e guarda evidência, inclusive das interrupções.

    capture retorna bytes de JPEG/PNG; press recebe uma tecla. Testes usam um
    transporte falso, enquanto o comando usa o teclado da própria página.
    """
    from PIL import Image

    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Duracao precisa ser positiva e finita.")
    pilot = VisualPilot(config, profile)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (("config", config), ("score-profile", profile)):
        (out/f"{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    start, frame = clock(), 0
    summary = {"status": "stopped", "reason": "duration_limit", "frames": 0}
    try:
        with (out/"events.jsonl").open("x", encoding="utf-8") as log:
            while clock()-start < seconds:
                capture_start = clock()
                payload = capture()
                capture_end = clock()
                with Image.open(BytesIO(payload)) as screenshot:
                    rgb = np.asarray(screenshot.convert("RGB"))
                    extension = ".png" if screenshot.format == "PNG" else ".jpg"
                image_name = f"{frame:05}{extension}"
                (out/image_name).write_bytes(payload)
                result = pilot.process(rgb, capture_end-start)
                # Uma decisão velha não deve entrar na fila depois de uma captura lenta.
                if clock()-capture_start > pilot.max_gap and result.get("key") != "Escape":
                    result = pilot.stop("stale_decision")
                event = {**result, "frame": frame, "image": image_name,
                         "capture_start": capture_start-start,
                         "capture_end": capture_end-start, "key_sent": False}
                try:
                    if result.get("key"):
                        press(result["key"])
                        event["key_sent"] = True
                        event["key_end"] = clock()-start
                finally:
                    # Mesmo uma falha do teclado deixa a decisão e a captura auditáveis.
                    log.write(json.dumps(event, allow_nan=False)+"\n")
                    log.flush()
                frame += 1
                summary = {"status": "stopped", "reason": "duration_limit",
                           "frames": frame, "last_confirmed_score": pilot.score,
                           "moves_hypothesis": pilot.moves}
                if result["status"] == "stopped":
                    summary["reason"] = result["reason"]
                    break
    except KeyboardInterrupt:
        summary.update(reason="user_interrupt", frames=frame)
    except Exception as error:
        summary.update(reason="transport_error", detail=str(error), frames=frame)
        raise
    finally:
        try:
            press("Escape")
        except Exception:
            # Fechar a janela já encerra o transporte; ainda salvamos o resumo.
            pass
        (out/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main():
    """Abre uma janela dedicada e só inicia após a preparação manual da partida."""
    parser = argparse.ArgumentParser(description="Google Snake: piloto visual experimental BFS")
    parser.add_argument("--config", type=Path, default=Path("examples/google-small-live.json"))
    parser.add_argument("--score-profile", type=Path, default=Path("calibrations/google-score-012.json"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--seconds", type=float, default=60)
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds precisa ser positivo e finito")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        parser.error('Instale: python -m pip install -e ".[browser-control]"; '
                     'depois: python -m playwright install chromium')
    config = json.loads(args.config.read_text(encoding="utf-8"))
    profile = json.loads(args.score_profile.read_text(encoding="utf-8"))
    VisualPilot(config, profile)  # Valida antes de abrir uma janela.
    out = args.out or Path("runs/google")/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if out.exists():
        parser.error(f"Pasta de resultados ja existe: {out}")
    width, height = config["viewport"]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        try:
            page = browser.new_page(viewport={"width": width, "height": height},
                                    device_scale_factor=1, locale="pt-BR")
            page.goto("https://www.google.com/fbx?fbx=snake_arcade")
            page.set_default_timeout(3000)
            print("Configure: uma maca, paredes, mapa pequeno, velocidade tartaruga, visual padrao.")
            print("Clique Jogar e deixe a cobra parada, sem apertar setas. Nao use reproducao automatica.")
            input("Volte ao terminal e pressione Enter para iniciar (Ctrl+C cancela): ")
            summary = run_session(
                lambda: page.screenshot(type="jpeg", quality=80, full_page=False),
                page.keyboard.press, config, profile, out, seconds=args.seconds)
            print(json.dumps(summary, indent=2))
            print(f"Capturas, decisoes e resumo: {out.resolve()}")
        finally:
            # Escape depende do jogo; fechar a janela própria garante o fim da sessão.
            browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
