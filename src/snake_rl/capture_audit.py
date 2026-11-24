"""Audita capturas e leituras de placar sem convertê-las em estados do agente.

Uma leitura de acessibilidade posterior ao print não é um placar sincronizado
com seus pixels. Mantemos os dois horários e relatamos lacunas explicitamente.
"""

import argparse
import json
import math
from pathlib import Path
import statistics

import numpy as np

from snake_rl.boards import PRESETS
from snake_rl.vision import detect_frame


def audit_timing(records, max_gap=.20):
    """Valida o relógio e mede intervalos entre finais de captura, sem corrigi-los."""
    if not records or not math.isfinite(max_gap) or max_gap <= 0:
        raise ValueError("Informe capturas e um limite positivo e finito.")
    durations, gaps, score_delays, issues = [], [], [], []
    previous = None
    for index, record in enumerate(records):
        start, end = record["start"], record["end"]
        score_end = record.get("score_read_end")
        times = [start, end] + ([] if score_end is None else [score_end])
        if (any(not math.isfinite(t) for t in times) or start < 0 or end < start
                or (score_end is not None and score_end < end)
                or (previous is not None and start < previous)):
            raise ValueError(f"Relogio de captura invalido no registro {index}.")
        durations.append(end-start)
        if score_end is not None:
            score_delays.append(score_end-end)
        if previous is not None:
            gap = end-previous
            if gap <= 0:
                raise ValueError("Finais de captura precisam avancar.")
            gaps.append(gap)
            if gap > max_gap:
                issues.append({"frame": index, "image": record["image"], "gap_seconds": gap})
        previous = end
    return {"frames": len(records), "max_gap_limit_seconds": max_gap,
            "capture_duration_median_seconds": statistics.median(durations),
            "end_gap_median_seconds": statistics.median(gaps) if gaps else None,
            "end_gap_max_seconds": max(gaps) if gaps else None,
            "score_read_delay_max_seconds": max(score_delays) if score_delays else None,
            "gap_violations": issues}


def audit_capture(document, base_dir, board, rect, max_gap=.20, *, score_profile=None):
    """Analisa todos os prints, inclusive após lacunas, apenas para diagnóstico."""
    from PIL import Image
    timing = audit_timing(document["records"], max_gap)
    events = []
    for record in document["records"]:
        with Image.open(Path(base_dir)/record["image"]) as capture:
            rgb = np.asarray(capture.convert("RGB"))
        # O zero é apenas argumento exigido pelo detector estático: não usamos
        # sua validação de comprimento/placar nem emitimos um Frame nesta auditoria.
        detection = detect_frame(rgb, rect, board, timestamp=record["end"], score=0).report
        event = {"image": record["image"], "capture_start": record["start"],
                       "capture_end": record["end"], "score_after": record["score_after"],
                       "score_read_end": record.get("score_read_end"),
                       "score_synchronized_with_pixels": False,
                       "eye_pairs": detection["eye_pairs"],
                       "food_candidates": detection["food_candidates"],
                       "ready_for_online_control": False}
        if score_profile is not None:
            from snake_rl.scoreboard import read_score
            reading = read_score(rgb, score_profile, max_score=board.area-3)
            event.update(pixel_score=reading,
                         score_after_disagrees=(reading["value"] != record["score_after"]
                                                if reading["accepted"] else None))
        events.append(event)
    return {"schema_version": 1, "mode": "capture_diagnostics_no_tracking_no_keyboard",
            "source": document["source"], "clock": document["clock"],
            "board": {"width": board.width, "height": board.height}, "rect": list(rect),
            "inputs_recorded": document.get("inputs", []), "timing": timing,
            "missing_eye_frames": [i for i, e in enumerate(events) if not e["eye_pairs"]],
            "events": events}


def main():
    """Cria um relatório novo; auditoria com lacunas termina com código 2."""
    parser = argparse.ArgumentParser(description="Auditar pixels e tempos de uma captura real")
    parser.add_argument("capture", type=Path)
    parser.add_argument("--rect", nargs=4, required=True, type=int)
    parser.add_argument("--preset", choices=PRESETS, default="google-normal")
    parser.add_argument("--max-gap", type=float, default=.20)
    parser.add_argument("--score-profile", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    document = json.loads(args.capture.read_text(encoding="utf-8"))
    profile = (json.loads(args.score_profile.read_text(encoding="utf-8"))
               if args.score_profile else None)
    report = audit_capture(document, args.capture.parent, PRESETS[args.preset], args.rect,
                           args.max_gap, score_profile=profile)
    if profile is not None:
        report["score_profile"] = args.score_profile.as_posix()
    report["source_capture"] = args.capture.as_posix()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
    print(json.dumps({"timing": report["timing"], "missing_eye_frames": report["missing_eye_frames"],
                      "report": str(args.out.resolve())}, indent=2))
    return 2 if report["timing"]["gap_violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
