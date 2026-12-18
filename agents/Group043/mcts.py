from math import log, sqrt, ceil
from collections import deque
import random
from time import perf_counter
from functools import cache
from copy import copy


from agents.Group043.simBoard import Board as SimBoard, SIZE
from src.Colour import Colour
from src.Move import Move



class BoardState:
    COLOURS = {Colour.RED: 1, Colour.BLUE: 2}

    def __init__(self, board):
        self.size = board.size
        if self.size != SIZE:
            raise ValueError(f"simBoard supports only {SIZE}x{SIZE} boards")
        self.board = SimBoard()
        for x, row in enumerate(board.tiles):
            for y, tile in enumerate(row):
                if tile.colour is not None:
                    self.play((x, y), tile.colour)

    def copy(self):
        state = BoardState.__new__(BoardState)
        state.size = self.size
        state.board = self.board.copy()
        return state

    def legal_moves(self):
        return [divmod(cell, self.size) for cell in self.board.legal_moves()]

    def play(self, move, colour):
        x, y = move
        self.board.play(x * self.size + y, self.COLOURS[colour])

    def won(self, colour):
        return self.board.winner() == self.COLOURS[colour]

    def undo(self, move):
        x, y = move
        assert self.board.history[-1] == x * self.size + y
        self.board.undo()


    def move_scores(self, player):
        """Rank empty cells by their participation in short paths for both sides."""
        cells, neighbors, n = self.board.cells, self.board.neighbors, self.size
        def distances(colour, reverse):
            dist = [1000] * (n*n)
            q = deque()
            for i in range(n):
                edge = n-1 if reverse else 0
                v = edge*n+i if colour == 1 else i*n+edge
                if cells[v] != 3-colour:
                    dist[v] = int(cells[v] == 0)
                    (q.append if dist[v] else q.appendleft)(v)
            while q:
                u = q.popleft()
                for v in neighbors[u]:
                    if cells[v] == 3-colour:
                        continue
                    cost = int(cells[v] == 0)
                    d = dist[u]+cost
                    if d < dist[v]:
                        dist[v] = d
                        (q.append if cost else q.appendleft)(v)
            return dist
        own = self.COLOURS[player]
        maps = [(distances(c, False), distances(c, True)) for c in (own, 3-own)]
        legal = self.board.legal_moves()
        if not legal:
            return {}
        paths = [[a[v]+b[v]-1 for v in legal] for a,b in maps]
        minima = [min(path) for path in paths]
        scores = {}
        for i,v in enumerate(legal):
            x,y = divmod(v,n)
            score = 0.0
            for k,weight in ((0, 1.0), (1, 1.15)):
                d = paths[k][i]
                if d < 1000:
                    score += weight * (2.0 / max(1, d) + 1.0 / (1+d-minima[k]))
            score += 0.12 * (1-max(abs(x-(n-1)/2),abs(y-(n-1)/2))/(n/2))
            scores[(x,y)] = score
        return scores


class Node:
    __slots__ = ('move', 'player', 'parent', 'children', 'untried',
                 'visits', 'wins', 'winner', 'ranked')

    def __init__(self, move, player, parent=None, legal_moves=(), winner=None):
        self.move = move
        self.player = player
        self.parent = parent
        self.children = []
        self.untried = list(legal_moves)
        self.visits = 0
        self.wins = 0
        self.winner = winner
        self.ranked = False

    @property
    def win_rate(self):
        return self.wins / self.visits if self.visits else 0.0


def uct_select(node, exploration):
    parent_log = 2 * log(max(1, node.visits))
    return max(node.children, key=lambda child: (
        child.win_rate + exploration * sqrt(parent_log / child.visits)
        if child.visits else float('inf')))


def robust_child(node):
    return max(node.children, key=lambda child: (child.visits, child.win_rate))


class MCTS:

    max_iterations = 500
    time_limit = 0.5
    root_width = 12
    reply_width = 6
    exploration = 0.7

    def __init__(self, *, rng=None):
        self.rng = rng if rng is not None else random
        self.last_iterations = 0
        self.last_root = None

    def expand(self, node, state, player):
        if not node.ranked:
            self.rng.shuffle(node.untried)
            if hasattr(state, 'move_scores'):
                scores = state.move_scores(player)
                node.untried.sort(key=lambda m: scores[m])
            node.ranked = True
        move = node.untried.pop()
        state.play(move, player)
        winner = player if state.won(player) else None
        child = Node(move, player, node, winner=winner)
        node.children.append(child)
        return child

    def rollout(self, state, player):
        moves = state.legal_moves()
        self.rng.shuffle(moves)
        other = Colour.opposite(player)
        # Guide the first few plies, then use cheap random completion.
        for _ in range(min(4, len(moves))):
            if not hasattr(state, 'move_scores'):
                break
            scores = state.move_scores(player)
            candidates = sorted(moves, key=scores.get, reverse=True)[:5]
            move = self.rng.choice(candidates)
            moves.remove(move)
            state.play(move, player)
            if state.won(player):
                return player
            player, other = other, player
        for move in moves:
            state.play(move, player)
            player, other = other, player
        return Colour.RED if state.won(Colour.RED) else Colour.BLUE

    @staticmethod
    def backpropagate(node, winner):
        while node is not None:
            node.visits += 1
            if node.player == winner:
                node.wins += 1
            node = node.parent

    def iteration(self, root, initial_state, player):
        state = initial_state.copy()
        node = root
        # Progressive widening: explore strong candidates first, but allow
        # more children as visits increase (no permanent move exclusion).
        while (not node.winner and node.children and
               (not node.untried or len(node.children) >= max(1, ceil(2 * sqrt(node.visits))))):
            node = self.selection_policy(node, self.exploration)
            state.play(node.move, player)
            player = Colour.opposite(player)
        if not node.winner and not node.untried:
            node.untried = shortlist(state, player, self.reply_width)
        if not node.winner and node.untried:
            node = self.expand(node, state, player)
            player = Colour.opposite(player)
        winner = node.winner or self.rollout(state, player)
        self.backpropagate(node, winner)

    def choose_move(self, board, colour, turn, opp_move=None):
        start = perf_counter()
        state = self.state_factory(board)
        moves = state.legal_moves()
        self.last_iterations = 0
        self.last_root = None
        if 0 not in state.board.cells:
            raise ValueError('No legal moves on a full board')
        if state.won(Colour.RED) or state.won(Colour.BLUE):
            raise ValueError('This game has already ended')

        if opp_move is not None and not opp_move.is_swap():
            state.opp_cell = opp_move.x * board.size + opp_move.y
        if turn == 2 and colour == Colour.BLUE and state.last is not None:
            centre = (board.size - 1) / 2
            dx, dy = opp_move.x - centre, opp_move.y - centre
            if max(abs(dx), abs(dy), abs(dx + dy)) <= board.size / 3:
                return Move(-1, -1)

        moves = shortlist(state, colour, self.root_width)
        if len(moves) == 1:
            return Move(*moves[0])

        opponent = Colour.opposite(colour)
        root = Node(None, opponent, legal_moves=moves)
        self.last_root = root
        deadline = start + self.time_limit
        while (self.last_iterations < self.max_iterations
               and perf_counter() < deadline):
            self.iteration(root, state, colour)
            self.last_iterations += 1
        if root.children:
            move = self.final_policy(root).move
        elif hasattr(state, 'move_scores'):
            move = max(moves, key=state.move_scores(colour).get)
        else:
            move = self.rng.choice(moves)
        return Move(*move)


STEPS = ((-1, 0), (-1, 1), (0, 1), (1, 0), (1, -1), (0, -1))


@cache
def geometry(n):
    repairs = []
    extensions = [[] for _ in range(n * n)]
    for i in range(n * n):
        x, y = divmod(i, n)
        ring = []
        for dx, dy in STEPS:
            r, c = x + dx, y + dy
            ring.append(r * n + c if 0 <= r < n and 0 <= c < n else None)

        options = []
        for k, gap in enumerate(ring):
            a, b = ring[k - 1], ring[(k + 1) % 6]
            if a is not None and b is not None and gap is not None:
                options.append((a, b, gap))
                if i < gap:
                    extensions[a].append((b, i, gap))
                    extensions[b].append((a, i, gap))
        repairs.append(options)

    top = list(range(n))
    left = list(range(0, n * n, n))
    edges = {Colour.RED: (top, [j + n * (n - 1) for j in top]),
             Colour.BLUE: (left, [j + n - 1 for j in left])}
    return repairs, extensions, edges


INFINITY = float('inf')


def distances(board, own, edge):
    cells = board.cells
    neighbours = board.neighbors
    cost = [INFINITY] * len(cells)
    queue = deque()
    for i in edge:
        if cells[i] == own:
            cost[i] = 0
            queue.appendleft(i)
        elif cells[i] == 0:
            cost[i] = 1
            queue.append(i)

    while queue:
        i = queue.popleft()
        for j in neighbours[i]:
            if cells[j] == own and cost[i] < cost[j]:
                cost[j] = cost[i]
                queue.appendleft(j)
            elif cells[j] == 0 and cost[i] + 1 < cost[j]:
                cost[j] = cost[i] + 1
                queue.append(j)
    return cost


class Paths:

    def __init__(self, state, colour):
        first, last = state.edges[colour]
        own = state.COLOURS[colour]
        a = distances(state.board, own, first)
        b = distances(state.board, own, last)
        self.distance = min(a[i] for i in last)
        self.through = {i: a[i] + b[i] - 1 for i, stone in enumerate(state.board.cells)
                        if stone == 0}
        self.best = {i for i, cost in self.through.items()
                     if cost == self.distance and cost < INFINITY}

    def pairs(self, state, colour):
        if self.distance != 2:
            return {}
        result = {}
        for i in self.best:
            probe = state.copy()
            probe.play(divmod(i, state.size), colour)
            result[i] = Paths(probe, colour).best
        return result


def fork_defences(empty, enemy_pairs, our_pairs):
    forks = {i: ends for i, ends in enemy_pairs.items() if len(ends) >= 2}
    if not forks:
        return empty

    safe = []
    for move in empty:
        replies = our_pairs.get(move)
        for start, ends in forks.items():
            if replies and start not in replies:
                continue
            if start != move and len(ends - {move}) >= 2:
                break
        else:
            safe.append(move)
    return safe


def repair(state, cut, colour):
    own = state.COLOURS[colour]
    cells = state.board.cells
    if cut is not None and cells[cut] == 3 - own:
        for a, b, gap in state.repairs[cut]:
            if cells[a] == cells[b] == own and cells[gap] == 0:
                return gap
    return None


def shortlist(state, colour, width):
    opponent = Colour.opposite(colour)
    mine = Paths(state, colour)
    theirs = Paths(state, opponent)
    n = state.size

    if mine.distance == 1:
        return [divmod(min(mine.best), n)]
    if theirs.distance == 1:
        return [divmod(min(theirs.best), n)]

    pairs = mine.pairs(state, colour)
    for i, replies in pairs.items():
        if len(replies) >= 2:
            return [divmod(i, n)]

    danger = theirs.pairs(state, opponent)
    empty = list(mine.through)
    candidates = fork_defences(empty, danger, pairs) or empty
    moves = [divmod(i, n) for i in candidates]
    if len(moves) == 1:
        return moves
    scores = state.move_scores(colour, mine, theirs)
    moves.sort(key=scores.get, reverse=True)
    return moves[:width]


def bridge_rollout(state, colour, rng):
    board = state.board
    free = board.legal_moves()
    rng.shuffle(free)
    other = Colour.opposite(colour)
    last = state.last
    for _ in range(len(free)):
        move = repair(state, last, colour)
        if move is None:
            while board.cells[free[-1]] != 0:
                free.pop()
            move = free.pop()
        board.play(move, state.COLOURS[colour])
        last = move
        colour, other = other, colour
    return Colour.RED if board.winner() == 1 else Colour.BLUE


class _PracticeBoard:

    def __init__(self, n):
        self.cells = [0] * (n * n)
        self.history = []
        self.edges = geometry(n)[2]
        self.neighbors = []
        for i in range(n * n):
            x, y = divmod(i, n)
            self.neighbors.append([(x + dx) * n + y + dy for dx, dy in STEPS
                                   if 0 <= x + dx < n and 0 <= y + dy < n])

    def copy(self):
        board = copy(self)
        board.cells = self.cells.copy()
        board.history = self.history.copy()
        return board

    def legal_moves(self):
        return [i for i, stone in enumerate(self.cells) if stone == 0]

    def play(self, cell, colour):
        self.cells[cell] = colour
        self.history.append(cell)

    def undo(self):
        self.cells[self.history.pop()] = 0

    def winner(self):
        for colour, (start, end) in self.edges.items():
            own = BoardState.COLOURS[colour]
            cost = distances(self, own, start)
            if any(cost[i] == 0 for i in end):
                return own
        return 0
