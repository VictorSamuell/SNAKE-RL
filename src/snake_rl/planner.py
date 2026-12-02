"""Referência programada: busca comida e verifica espaço de fuga após crescer."""

from collections import deque

from snake_rl.core import DIRECTIONS, hamiltonian_cycle


class GoogleCyclePlanner:
    """Entra no ciclo a partir da posição inicial conhecida do mapa pequeno.

    Primeiro segue até a coluna direita. Depois percorre o ciclo invertido.
    A entrada ainda exige checar o corpo; a garantia matemática do ciclo só
    vale após todos os segmentos estarem alinhados ao percurso.
    """

    def __init__(self, board):
        """Fixa o percurso para o mapa 10×9 usado na calibração do navegador."""
        if (board.width, board.height) != (10, 9):
            raise ValueError("Entrada no ciclo calibrada somente para 10x9.")
        route = list(reversed(hamiltonian_cycle(board=board)))
        self.successors = dict(zip(route, route[1:]+route[:1]))
        self.joining = True

    def choose(self, body, food, direction):
        """Recusa uma entrada incompatível ou colisão; não supõe alinhamento inicial."""
        head = body[0]
        if self.joining and head[0] == 9:
            self.joining = False
        if self.joining:
            if head[1] != 4 or direction != 1:
                return None, "cycle_entry_mismatch"
            target = (head[0]+1, head[1])
        else:
            target = self.successors[head]
        candidate = DIRECTIONS.index((target[0]-head[0], target[1]-head[1]))
        if (candidate-direction) % 4 == 2 or advance(body, target, food) is None:
            return None, "cycle_entry_or_tracking_collision"
        aligned = all(self.successors[b] == a for a, b in zip(body, body[1:]))
        return candidate, "hamiltonian_cycle" if aligned else "joining_hamiltonian_cycle"


def shortest_path(start, target, blocked, board):
    """BFS no grid sem pesos; retorna passos após a origem ou None se não há rota."""
    if target is None:
        return None
    parents = {start: None}
    queue = deque([start])
    while queue:
        point = queue.popleft()
        if point == target:
            path = []
            while point != start:
                path.append(point)
                point = parents[point]
            return list(reversed(path))
        for dx, dy in DIRECTIONS:
            nxt = (point[0]+dx, point[1]+dy)
            if (0 <= nxt[0] < board.width and 0 <= nxt[1] < board.height
                    and nxt not in blocked and nxt not in parents):
                parents[nxt] = point
                queue.append(nxt)
    return None


def advance(body, target, food):
    """Simula o movimento, incluindo a casa da cauda que fica livre sem crescimento."""
    growing = target == food
    occupied = body if growing else body[:-1]
    if target in occupied:
        return None
    return (target,) + (tuple(body) if growing else tuple(body[:-1]))


def choose_direction(body, food, direction, board):
    """Prefere a menor rota com fuga; segue a cauda como alternativa, sem garantia de vitória."""
    body = tuple(body)
    route = shortest_path(body[0], food, set(body[1:]), board)
    if route:
        virtual = body
        for point in route:
            virtual = advance(virtual, point, food)
            if virtual is None:
                break
        if virtual is not None and (len(virtual) == board.area or shortest_path(
                virtual[0], virtual[-1], set(virtual[1:-1]), board) is not None):
            dx, dy = route[0][0]-body[0][0], route[0][1]-body[0][1]
            candidate = DIRECTIONS.index((dx, dy))
            if (candidate-direction) % 4 != 2:
                return candidate, "food_path_with_tail_escape"
    route = shortest_path(body[0], body[-1], set(body[1:-1]), board)
    if route:
        delta = (route[0][0]-body[0][0], route[0][1]-body[0][1])
        candidate = DIRECTIONS.index(delta)
        if (candidate-direction) % 4 != 2:
            return candidate, "follow_tail"
    # Avalia as saídas imediatas quando a busca estática não encontra a cauda.
    for candidate in (direction, (direction-1) % 4, (direction+1) % 4):
        dx, dy = DIRECTIONS[candidate]
        target = (body[0][0]+dx, body[0][1]+dy)
        if (0 <= target[0] < board.width and 0 <= target[1] < board.height
                and advance(body, target, food) is not None):
            return candidate, "legal_fallback"
    return None, "no_legal_move"
