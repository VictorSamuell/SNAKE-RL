"""Comandos do laboratório: treino, avaliação e visualização.

Execute ``snake-rl --help`` para consultar as opções. O arquivo coordena as
bibliotecas; as regras do jogo permanecem em core.py e a observação em env.py.
"""

import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import platform
import random
import statistics

from snake_rl.boards import Board, PRESETS, resolve_board
from snake_rl.core import CycleAgent, ShortcutCycleAgent, hamiltonian_cycle
from snake_rl.env import SnakeEnv


def positive(value):
    """Valida opções numéricas do terminal antes de iniciar uma execução."""
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Use um inteiro positivo.")
    return number


def make_policy(agent, env, seed, model_path=None):
    """Retorna uma função que recebe observação e escolhe uma ação.

    Cada jogador usa a mesma interface: o aleatório sorteia, o ciclo consulta
    o estado do jogo e o DQN usa o vetor de observação como entrada da rede.
    """
    if agent == "random":
        # RNG separado: sortear ações não interfere no sorteio das frutas.
        rng = random.Random(seed)
        return lambda obs: rng.randrange(3)
    if agent in ("cycle", "shortcut"):
        cycle = (ShortcutCycleAgent if agent == "shortcut" else CycleAgent)(board=env.game.board)
        return lambda obs: cycle.act(env.game)
    if model_path is None:
        raise ValueError("Informe --model com o caminho do modelo DQN.")
    # Importação adiada: jogadores sem rede não precisam carregar o PyTorch.
    from stable_baselines3 import DQN
    # Passar env ao load também verifica compatibilidade, incluindo o tamanho.
    model = DQN.load(model_path, env=env, device="cpu")
    # Igualdade de área não basta: 4×6 e 6×4 têm o mesmo tamanho de vetor,
    # mas vizinhanças diferentes. Modelos novos guardam também a geometria.
    geometry = {"width": env.game.width, "height": env.game.height}
    saved_geometry = getattr(model, "snake_board", None)
    if saved_geometry is not None and saved_geometry != geometry:
        raise ValueError("O modelo foi treinado para outras dimensoes de tabuleiro.")
    if saved_geometry is None and env.game.board.square_size is None:
        raise ValueError("Modelo antigo sem dimensoes: use o tabuleiro quadrado original.")
    # Na avaliação, escolhemos a maior estimativa Q sem exploração aleatória.
    return lambda obs: int(model.predict(obs, deterministic=True)[0])


def evaluate(agent, size, episodes, seed, model_path=None, *, board: Board | None = None):
    """Executa partidas sem treino e devolve um relatório agregado e por seed.

    Comparações devem usar as mesmas regras e tamanho. Uma seed define o fluxo
    aleatório, mas trajetórias diferentes podem gerar posições de fruta
    diferentes, pois as casas livres também mudam com as decisões do agente.
    """
    if episodes < 1:
        raise ValueError("A avaliacao precisa de pelo menos uma partida.")
    env = SnakeEnv(size, board=board)
    policy = make_policy(agent, env, seed, model_path)
    rows = []
    try:
        for episode in range(episodes):
            episode_seed = seed + episode
            # Reiniciar também o RNG das ações permite reproduzir uma partida
            # aleatória isolada sem executar as partidas anteriores do relatório.
            if agent == "random":
                policy = make_policy(agent, env, episode_seed)
            obs, info = env.reset(seed=episode_seed)
            episode_return = 0.0
            while True:
                obs, reward, terminated, truncated, info = env.step(policy(obs))
                episode_return += reward
                if terminated or truncated:
                    break
            # Guardar cada partida ajuda a investigar falhas escondidas na média.
            rows.append({"seed": episode_seed, **info, "return": episode_return})
    finally:
        env.close()
    wins = sum(row["is_success"] for row in rows)
    # mean_steps considera todas as partidas: morrer cedo também reduz a média.
    # Portanto, sempre examine essa métrica junto com vitórias e ocupação.
    return {
        "schema_version": 2, "agent": agent, "size": env.game.board.square_size,
        "width": env.game.width, "height": env.game.height,
        "preset": env.game.board.preset, "episodes": episodes,
        "first_seed": seed, "model": str(model_path) if model_path else None,
        "wins": wins, "win_rate": wins / episodes,
        "mean_score": statistics.mean(row["score"] for row in rows),
        "mean_occupancy": statistics.mean(row["occupancy"] for row in rows),
        "mean_steps": statistics.mean(row["steps"] for row in rows),
        "results": rows,
    }


def save_report(report, output: Path | None = None) -> Path:
    """Salva uma avaliação nova sem sobrescrever registros históricos.

    Sem --out, cada execução recebe seu próprio nome dentro de runs/evaluations.
    Esta função é chamada pelo comando evaluate; watch não salva relatórios.
    """
    if output is None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        geometry = f"{report['width']}x{report['height']}"
        output = Path("runs/evaluations") / f"{stamp}-{report['agent']}-{geometry}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    # O modo x exige um arquivo novo, inclusive se duas execuções competirem.
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    return output.resolve()


def add_board_options(parser):
    """Permite escolher um preset ou manter --size para quadrados de laboratório."""
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--size", type=positive, help="Lado do tabuleiro quadrado (minimo 4)")
    group.add_argument("--preset", choices=PRESETS,
                       help="Tamanho predefinido; padrao: lab-8 (8x8)")


def train(args):
    """Treina DQN em CPU, registra os episódios e salva configuração e modelo.

    Checkpoints preservam pesos e parâmetros do modelo, não o replay buffer.
    Interromper com Ctrl+C salva a rede atual, mas não oferece retomada exata.
    """
    import torch
    from stable_baselines3 import DQN
    from stable_baselines3.common.callbacks import CheckpointCallback
    from stable_baselines3.common.env_checker import check_env
    from stable_baselines3.common.monitor import Monitor

    torch.set_num_threads(args.threads)
    output = args.out or Path("runs") / datetime.now().strftime("dqn-%Y%m%d-%H%M%S")
    output.mkdir(parents=True, exist_ok=False)  # Protege treinos anteriores.
    env = SnakeEnv(board=args.board)
    # Descobre incompatibilidades com a biblioteca antes de gastar tempo treinando.
    check_env(env)
    # Monitor gera uma linha por episódio, incluindo resultado e recompensa.
    env = Monitor(env, str(output / "train.monitor.csv"),
                  info_keywords=("score", "is_success", "reason"))
    config = {
        "algorithm": "DQN", "size": args.board.square_size, "seed": args.seed,
        "width": args.board.width, "height": args.board.height,
        "preset": args.board.preset,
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
    # A MLP estima um valor Q para cada ação: retorno futuro descontado, não
    # probabilidade de vitória. Não recebe demonstrações do agente de ciclo.
    # buffer_size limita experiências armazenadas; batch_size define quantas
    # transições sorteamos por atualização. learning_starts adia os ajustes até
    # termos experiências suficientes. A cada 4 passos, fazemos uma atualização.
    # gamma desconta recompensas distantes. A rede-alvo é sincronizada a cada
    # 1000 passos para estabilizar os alvos usados no aprendizado.
    # A exploração cai de 1 (padrão da biblioteca) para 0,05 nos primeiros 40%
    # do orçamento de treino. A avaliação posterior não usa essa exploração.
    model = DQN(
        "MlpPolicy", env, learning_rate=1e-4, buffer_size=50_000,
        learning_starts=args.learning_starts, batch_size=64, gamma=0.99,
        train_freq=4, gradient_steps=1, target_update_interval=1000,
        exploration_fraction=0.4, exploration_final_eps=0.05,
        policy_kwargs={"net_arch": [128, 128]}, seed=args.seed,
        device="cpu", verbose=1,
    )
    # O SB3 salva atributos personalizados junto com o modelo e os checkpoints.
    model.snake_board = {"width": args.board.width, "height": args.board.height}
    try:
        # log_interval conta episódios; save_freq conta chamadas de step neste
        # treino com um único ambiente. Os checkpoints permitem comparar fases.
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
        # Mesmo após interrupção, deixamos registrado quanto foi executado.
        config["actual_steps"] = model.num_timesteps
        model.save(output / "model")
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        env.close()
    print(f"Modelo: {output / 'model.zip'}")


def main():
    """Interpreta o terminal, valida as opções e encaminha ao comando escolhido."""
    parser = argparse.ArgumentParser(description="Snake RL Lab: jogar, treinar e medir.")
    commands = parser.add_subparsers(dest="command", required=True)
    training = commands.add_parser("train", help="Treinar DQN sem janela")
    add_board_options(training)
    training.add_argument("--steps", type=positive, default=200_000,
                          help="Total de movimentos de treino, somando todas as partidas")
    training.add_argument("--seed", type=int, default=42,
                          help="Seed de reproducao do treino; nao e uma quantidade")
    training.add_argument("--learning-starts", type=positive, default=2000)
    training.add_argument("--threads", type=positive, default=1)
    training.add_argument("--out", type=Path)
    for name in ("evaluate", "watch"):
        # Os dois comandos usam os mesmos agentes, seeds e arquivos de modelo.
        command = commands.add_parser(name, help="Avaliar agentes" if name == "evaluate"
                                      else "Assistir ao agente em uma janela")
        command.add_argument("--agent", choices=("random", "cycle", "shortcut", "dqn"),
                             default="cycle" if name == "watch" else "random")
        add_board_options(command)
        command.add_argument("--model", type=Path)
        command.add_argument("--seed", type=int, default=10_000,
                             help="Seed do sorteio (padrao 10000); nao conta treinos")
        if name == "evaluate":
            command.add_argument("--episodes", type=positive, default=100,
                                 help="Quantidade de partidas de avaliacao, sem treinar")
            command.add_argument("--out", type=Path,
                                 help="JSON novo; sem esta opcao salva em runs/evaluations/")
        else:
            command.add_argument("--fps", type=positive, default=12)
    args = parser.parse_args()
    try:
        args.board = resolve_board(args.size, args.preset)
        if args.command != "train" and args.agent in ("cycle", "shortcut"):
            hamiltonian_cycle(board=args.board)  # Erro claro antes de abrir a janela.
    except ValueError as error:
        parser.error(str(error))
    if args.command != "train" and args.agent == "dqn" and args.model is None:
        parser.error("O agente dqn exige --model.")
    if args.command == "train":
        train(args)
    elif args.command == "evaluate":
        if args.out and args.out.exists():
            parser.error("O arquivo de saida ja existe. Escolha outro --out para preservar o historico.")
        report = evaluate(args.agent, args.size, args.episodes, args.seed, args.model,
                          board=args.board)
        print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))
        output = save_report(report, args.out)
        print(f"Relatorio salvo em: {output}")
    else:
        # Treinos e avaliações não precisam de Tkinter nem de uma tela disponível.
        from snake_rl.viewer import watch
        watch(args)


if __name__ == "__main__":
    # Também permite executar: python -m snake_rl.cli ...
    main()
