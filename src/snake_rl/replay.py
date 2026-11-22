"""Reproduz detecções registradas e audita decisões; nunca envia teclas ao navegador."""

import argparse
import json
from pathlib import Path

from snake_rl.boards import Board
from snake_rl.cli import make_policy
from snake_rl.env import SnakeEnv
from snake_rl.google_adapter import action_to_key
from snake_rl.tracking import Frame, SnakeTracker


def decode_frame(value):
    """Converte um registro JSON para a detecção discreta esperada pelo rastreador."""
    points = [tuple(point) for point in value["occupied"]]
    if len(set(points)) != len(points):
        raise ValueError("A deteccao contem celulas repetidas.")
    return Frame(value["timestamp"], tuple(value["head"]), frozenset(points),
                 tuple(value["food"]) if value["food"] is not None else None,
                 value["score"], value.get("clear", True))


def replay(document, model_path=None, max_gap_seconds=.20):
    """Interrompe no primeiro erro e só decide em estados novos e consistentes.

    Os registros precisam declarar origem, dimensões e corpo inicial ordenado.
    A origem diferencia dados sintéticos de evidências capturadas no Google.
    """
    board = Board(document["width"], document["height"])
    records = document["frames"]
    if not records or not document.get("source"):
        raise ValueError("Informe origem e pelo menos um frame.")
    tracker = SnakeTracker(board, max_gap_seconds)
    env = SnakeEnv(board=board)
    policy = make_policy("dqn", env, 0, model_path) if model_path else None
    events = []
    try:
        for index, value in enumerate(records):
            event = {"frame": index, "timestamp": value.get("timestamp"), "key": None}
            try:
                frame = decode_frame(value)
                if index == 0:
                    tracker.initialize(frame, document["initial_body"], document["initial_idle_steps"])
                    changed = True
                else:
                    changed = tracker.update(frame)
                event.update(status="won" if tracker.won else tracker.reason,
                             moves=tracker.moves, score=frame.score)
                if changed and not tracker.won and policy:
                    action = policy(tracker.observation())
                    event.update(action=action, key=action_to_key(tracker.direction, action))
            except (ValueError, KeyError, TypeError) as error:
                event.update(status="blocked", error=str(error))
                events.append(event)
                break
            events.append(event)
    finally:
        env.close()
    return {"source": document["source"], "mode": "offline_replay_no_keyboard",
            "width": board.width, "height": board.height,
            "model": str(model_path) if model_path else None,
            "processed_frames": len(events), "input_frames": len(records),
            "blocked": events[-1]["status"] == "blocked", "events": events}


def main():
    """Permite inspecionar uma sequência e, opcionalmente, consultar um modelo salvo."""
    parser = argparse.ArgumentParser(description="Auditar rastreamento sem controlar o navegador")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--max-gap", type=float, default=.20)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    document = json.loads(args.trace.read_text(encoding="utf-8"))
    report = replay(document, args.model, args.max_gap)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
    print(json.dumps(report, indent=2))
    if report["blocked"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
