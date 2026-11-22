"""Command line entry points. Run `snake-rl --help`."""

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import platform
import random
import statistics

from snake_rl.core import CycleAgent
from snake_rl.env import SnakeEnv


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Use um inteiro positivo.")
    return number


def make_policy(agent, env, seed, model_path=None):
    if agent == "random":
        rng = random.Random(seed)
        return lambda obs: rng.randrange(3)
    if agent == "cycle":
        cycle = CycleAgent(env.game.size)
        return lambda obs: cycle.act(env.game)
    if model_path is None:
        raise ValueError("Informe --model com o caminho do modelo DQN.")
    from stable_baselines3 import DQN
    model = DQN.load(model_path, env=env, device="cpu")
    return lambda obs: int(model.predict(obs, deterministic=True)[0])


def evaluate(agent, size, episodes, seed, model_path=None):
    env = SnakeEnv(size)
    policy = make_policy(agent, env, seed, model_path)
    rows = []
    try:
        for episode in range(episodes):
            episode_seed = seed + episode
            # Re-seed random actions too, so each episode is independently replayable.
            if agent == "random":
                policy = make_policy(agent, env, episode_seed)
            obs, info = env.reset(seed=episode_seed)
            episode_return = 0.0
            while True:
                obs, reward, terminated, truncated, info = env.step(policy(obs))
                episode_return += reward
                if terminated or truncated:
                    break
            rows.append({"seed": episode_seed, **info, "return": episode_return})
    finally:
        env.close()
    wins = sum(row["is_success"] for row in rows)
    return {
        "agent": agent, "size": size, "episodes": episodes,
        "first_seed": seed, "model": str(model_path) if model_path else None,
        "wins": wins, "win_rate": wins / episodes,
        "mean_score": statistics.mean(row["score"] for row in rows),
        "mean_occupancy": statistics.mean(row["occupancy"] for row in rows),
        "mean_steps": statistics.mean(row["steps"] for row in rows),
        "results": rows,
    }


def train(args):
    import torch
    from stable_baselines3 import DQN
    from stable_baselines3.common.callbacks import CheckpointCallback
    from stable_baselines3.common.env_checker import check_env
    from stable_baselines3.common.monitor import Monitor

    torch.set_num_threads(args.threads)
    output = args.out or Path("runs") / datetime.now().strftime("dqn-%Y%m%d-%H%M%S")
    output.mkdir(parents=True, exist_ok=False)
    env = SnakeEnv(args.size)
    check_env(env)
    env = Monitor(env, str(output / "train.monitor.csv"),
                  info_keywords=("score", "is_success", "reason"))
    config = {
        "algorithm": "DQN", "size": args.size, "seed": args.seed,
        "requested_steps": args.steps, "learning_starts": args.learning_starts,
        "threads": args.threads, "device": "cpu",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "versions": {pkg: version(pkg) for pkg in
                     ("snake-rl-lab", "numpy", "gymnasium", "stable-baselines3", "torch")},
        "status": "running",
    }
    config_path = output / "config.json"
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    model = DQN(
        "MlpPolicy", env, learning_rate=1e-4, buffer_size=50_000,
        learning_starts=args.learning_starts, batch_size=64, gamma=0.99,
        train_freq=4, gradient_steps=1, target_update_interval=1000,
        exploration_fraction=0.4, exploration_final_eps=0.05,
        policy_kwargs={"net_arch": [128, 128]}, seed=args.seed,
        device="cpu", verbose=1,
    )
    try:
        model.learn(total_timesteps=args.steps, log_interval=100,
                    callback=CheckpointCallback(save_freq=10_000,
                                                save_path=str(output / "checkpoints")))
        config["status"] = "completed"
    except KeyboardInterrupt:
        config["status"] = "interrupted"
        print("\nTreino interrompido; salvando o progresso atual.")
    except Exception:
        config["status"] = "failed"
        raise
    finally:
        config["actual_steps"] = model.num_timesteps
        model.save(output / "model")
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        env.close()
    print(f"Modelo: {output / 'model.zip'}")


def main():
    parser = argparse.ArgumentParser(description="Snake RL Lab: jogar, treinar e medir.")
    commands = parser.add_subparsers(dest="command", required=True)
    training = commands.add_parser("train", help="Treinar DQN sem janela")
    training.add_argument("--size", type=positive, default=8)
    training.add_argument("--steps", type=positive, default=200_000)
    training.add_argument("--seed", type=int, default=42)
    training.add_argument("--learning-starts", type=positive, default=2000)
    training.add_argument("--threads", type=positive, default=1)
    training.add_argument("--out", type=Path)
    for name in ("evaluate", "watch"):
        command = commands.add_parser(name, help="Avaliar agentes" if name == "evaluate"
                                      else "Assistir ao agente em uma janela")
        command.add_argument("--agent", choices=("random", "cycle", "dqn"),
                             default="cycle" if name == "watch" else "random")
        command.add_argument("--size", type=positive, default=8)
        command.add_argument("--model", type=Path)
        command.add_argument("--seed", type=int, default=10_000)
        if name == "evaluate":
            command.add_argument("--episodes", type=positive, default=100)
            command.add_argument("--out", type=Path)
        else:
            command.add_argument("--fps", type=positive, default=12)
    args = parser.parse_args()
    if args.size < 4 or args.size % 2:
        parser.error("--size deve ser par e maior ou igual a 4.")
    if args.command != "train" and args.agent == "dqn" and args.model is None:
        parser.error("O agente dqn exige --model.")
    if args.command == "train":
        train(args)
    elif args.command == "evaluate":
        report = evaluate(args.agent, args.size, args.episodes, args.seed, args.model)
        print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    else:
        from snake_rl.viewer import watch
        watch(args)


if __name__ == "__main__":
    main()
