"""Carregamento do modelo do piloto, antes de começar a capturar o navegador."""

import hashlib
from importlib.metadata import version
from pathlib import Path

from snake_rl.boards import PRESETS


def load_google_policy(model_path):
    """Valida a geometria 10×9 e prepara inferência determinística em CPU.

    Reutiliza a validação do laboratório. A rede não aprende nesta sessão e
    não recebe ações substitutas de BFS/ciclo. O hash identifica os pesos usados.
    """
    import torch
    from snake_rl.cli import make_policy
    from snake_rl.env import SnakeEnv

    path = Path(model_path).resolve()
    if not path.is_file():
        raise ValueError(f"Modelo nao encontrado: {path}. Informe o arquivo .zip completo.")
    torch.set_num_threads(1)
    env = SnakeEnv(board=PRESETS["google-small"])
    try:
        policy = make_policy("dqn", env, 0, path)
        observation, _ = env.reset(seed=0)
        policy(observation)  # Aquecimento antes de iniciar os relógios da captura.
    except ValueError as error:
        raise ValueError("O piloto DQN exige um modelo treinado para google-small (10x9). "
                         "O modelo 4x4 nao e compativel. " + str(error)) from error
    finally:
        env.close()
    metadata = {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "width": 10, "height": 9, "device": "cpu", "threads": 1,
                "deterministic": True, "training": False,
                "versions": {name: version(name) for name in ("torch", "stable-baselines3")}}
    return policy, metadata
