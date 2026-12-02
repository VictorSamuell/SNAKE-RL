"""Regras do Snake sem gráficos ou bibliotecas de IA.

As coordenadas são (x, y), com origem no canto superior esquerdo: x cresce
para a direita e y para baixo. Mesma seed e mesmas ações reproduzem a partida.
"""

from dataclasses import dataclass
import random

from snake_rl.boards import Board

# Índices em sentido horário: cima, direita, baixo e esquerda.
# Somar uma volta e usar módulo 4 converte uma ação relativa em direção absoluta.
DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))
TURNS = (0, -1, 1)  # Ações: 0 segue em frente, 1 vira à esquerda, 2 à direita.


@dataclass(frozen=True)
class Transition:
    """Resultado imutável de um movimento.

    reward é o feedback numérico para o treino; terminated indica vitória ou
    colisão; truncated indica interrupção pelo limite de passos sem comida.
    reason permite explicar o resultado sem deduzi-lo apenas pela recompensa.
    """
    reward: float
    terminated: bool
    truncated: bool
    reason: str


def hamiltonian_cycle(size: int = 8, *, board: Board | None = None) -> list[tuple[int, int]]:
    """Numera um ciclo que visita todas as casas de um retângulo compatível.

    A primeira linha fica reservada para o retorno. Nas outras linhas, cada
    coluna é percorrida no sentido oposto ao da anterior, formando o zigue-zague.
    O último ponto é vizinho do primeiro: não repetimos a origem na lista.
    """
    board = board or Board(size, size)
    if not board.supports_cycle:
        raise ValueError(
            f"O tabuleiro {board.width}x{board.height} tem dois lados impares e nao "
            "admite ciclo Hamiltoniano. Use --agent random ou --agent dqn; "
            "para cycle, escolha google-small, google-large ou --size par."
        )
    # A construção por colunas exige largura par. Se só a altura for par,
    # construímos no retângulo transposto e trocamos x por y ao final.
    if board.width % 2:
        transposed = hamiltonian_cycle(board=Board(board.height, board.width))
        return [(y, x) for x, y in transposed]
    cycle = [(0, 0)]
    for x in range(board.width):
        rows = range(1, board.height) if x % 2 == 0 else range(board.height - 1, 0, -1)
        cycle.extend((x, y) for y in rows)
    # Fecha o percurso pela linha superior, voltando em direção à origem.
    cycle.extend((x, 0) for x in range(board.width - 1, 0, -1))
    return cycle


class SnakeGame:
    """Estado de uma partida e suas transições, sem escolher as ações do jogador."""

    def __init__(self, size: int = 8, *, board: Board | None = None):
        """Valida o tabuleiro e cria um gerador aleatório exclusivo desta partida."""
        self.board = board or Board(size, size)
        self.width, self.height = self.board.width, self.board.height
        self.size = self.board.square_size  # Compatibilidade com quadrados antigos.
        # Retângulos com altura par podem ter um ciclo que começa horizontalmente.
        # O corpo inicial precisa respeitar essa orientação. No ímpar × ímpar,
        # o jogo continua válido, mas o jogador de ciclo não está disponível.
        initial_path = (hamiltonian_cycle(board=self.board)[:3]
                        if self.board.supports_cycle else [(0, 0), (0, 1), (0, 2)])
        self._initial_snake = list(reversed(initial_path))
        # Evita episódios infinitos de agentes que circulam sem procurar comida.
        self.max_idle_steps = 4 * self.board.area
        self.rng = random.Random()
        self.reset()

    def reset(self, seed: int | None = None) -> None:
        """Recomeça com três segmentos; uma seed explícita reinicia o sorteio."""
        if seed is not None:
            self.rng.seed(seed)
        # A lista começa pela cabeça; o último elemento é a cauda.
        # Esta posição já respeita a ordem do ciclo, necessária ao agente básico.
        self.snake = self._initial_snake.copy()
        head, neck = self.snake[:2]
        self.direction = DIRECTIONS.index((head[0] - neck[0], head[1] - neck[1]))
        self.score = self.steps = self.idle_steps = 0
        self.done = False
        self.reason = "playing"
        self._spawn_food()

    def _spawn_food(self) -> None:
        """Sorteia uniformemente uma casa livre; None significa tabuleiro cheio."""
        occupied = set(self.snake)
        free = [(x, y) for y in range(self.height) for x in range(self.width)
                if (x, y) not in occupied]
        self.food = self.rng.choice(free) if free else None

    def step(self, action: int) -> Transition:
        """Aplica um movimento, atualiza o corpo e calcula recompensa e término.

        O jogador escolhe apenas frente/esquerda/direita: não existe meia-volta.
        Após vitória, colisão ou interrupção, é necessário chamar reset().
        """
        if self.done:
            raise RuntimeError("A partida terminou. Chame reset().")
        if action not in (0, 1, 2):
            raise ValueError("Acao deve ser 0 (frente), 1 (esquerda) ou 2 (direita).")
        self.direction = (self.direction + TURNS[action]) % 4
        dx, dy = DIRECTIONS[self.direction]
        x, y = self.snake[0]
        head = (x + dx, y + dy)
        growing = head == self.food
        # Sem comer, a cauda sai de sua casa neste mesmo movimento; entrar ali
        # é permitido. Ao crescer, a cauda fica e todo o corpo continua ocupado.
        occupied = self.snake if growing else self.snake[:-1]
        self.steps += 1
        if not (0 <= head[0] < self.width and 0 <= head[1] < self.height):
            return self._finish(-1.0, "wall")
        if head in occupied:
            return self._finish(-1.0, "body")
        self.snake.insert(0, head)
        if growing:
            # Crescer é inserir a cabeça sem remover a cauda.
            self.score += 1
            self.idle_steps = 0
            self._spawn_food()
            if self.food is None:
                # A recompensa final substitui o +1 da última fruta.
                return self._finish(10.0, "win")
            return Transition(1.0, False, False, "food")
        self.snake.pop()  # Movimento normal mantém o comprimento constante.
        self.idle_steps += 1
        if self.idle_steps >= self.max_idle_steps:
            # Este corte é um limite de execução, diferente de morrer no jogo.
            self.done = True
            self.reason = "timeout"
            return Transition(0.0, False, True, "timeout")
        return Transition(0.0, False, False, "playing")

    def _finish(self, reward: float, reason: str) -> Transition:
        """Encerra por uma condição natural do jogo: colisão ou vitória."""
        self.done, self.reason = True, reason
        return Transition(reward, True, False, reason)


class CycleAgent:
    """Referência programada que segue um ciclo; não usa rede neural.

    Deve começar no reset padrão, com o corpo alinhado. O agente não valida
    todas as configurações possíveis do corpo nem implementa atalhos.
    """
    def __init__(self, size: int = 8, *, board: Board | None = None):
        """Pré-calcula a próxima casa de cada posição, incluindo o fechamento."""
        cycle = hamiltonian_cycle(size, board=board)
        # Consulta direta: decidir não exige buscar caminhos a cada movimento.
        self.successors = dict(zip(cycle, cycle[1:] + cycle[:1]))

    def act(self, game: SnakeGame) -> int:
        """Converte a próxima casa do ciclo em uma das três ações relativas."""
        head = game.snake[0]
        target = self.successors[head]
        delta = (target[0] - head[0], target[1] - head[1])
        direction = DIRECTIONS.index(delta)
        turn = (direction - game.direction) % 4
        # Diferença 2 exigiria meia-volta, ação proibida nas regras do Snake.
        if turn == 2:
            raise ValueError("A cobra nao esta alinhada ao ciclo de referencia.")
        return {0: 0, 3: 1, 1: 2}[turn]  # -1 equivale a 3 após módulo 4.


class ShortcutCycleAgent(CycleAgent):
    """Corta caminho conservando a ordem do corpo no ciclo, sem aprendizado.

    O salto nunca passa a cauda nem a comida na numeração circular. Assim a
    próxima casa do ciclo continua sendo uma saída disponível. A cauda só pode
    ser alcançada no mesmo movimento quando não há crescimento.
    """

    def __init__(self, size: int = 8, *, board: Board | None = None):
        """Numera o percurso que já é compatível com o início do simulador."""
        super().__init__(size, board=board)
        self.indices = {point: index for index, point in enumerate(self.successors)}
        self.area = len(self.indices)

    def act(self, game: SnakeGame) -> int:
        """Escolhe o maior avanço legal sem alterar a ordem circular dos segmentos."""
        ids = [self.indices[point] for point in reversed(game.snake)]
        span = sum((b-a) % self.area for a, b in zip(ids, ids[1:]))
        if len(set(ids)) != len(ids) or span >= self.area:
            raise ValueError("O corpo precisa respeitar a ordem circular do ciclo.")
        head, tail = ids[-1], ids[0]
        gap = (tail-head) % self.area
        food_distance = ((self.indices[game.food]-head) % self.area
                         if game.food is not None else self.area)
        candidates = []
        for action, turn in enumerate(TURNS):
            direction = (game.direction+turn) % 4
            dx, dy = DIRECTIONS[direction]
            target = (game.snake[0][0]+dx, game.snake[0][1]+dy)
            if target not in self.indices:
                continue
            distance = (self.indices[target]-head) % self.area
            growing = target == game.food
            occupied = game.snake if growing else game.snake[:-1]
            if (target not in occupied and 0 < distance <= food_distance
                    and (distance < gap or distance == gap and not growing)):
                candidates.append((distance, -action, action))
        if not candidates:
            raise ValueError("Sem movimento compatível com o ciclo e a direção atual.")
        return max(candidates)[2]
