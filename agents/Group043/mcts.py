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
        self.board = SimBoard() if self.size == SIZE else _PracticeBoard(self.size)
        for x, row in enumerate(board.tiles):
            for y, tile in enumerate(row):
                if tile.colour is not None:
                    self.board.play(x * self.size + y, self.COLOURS[tile.colour])
        self.repairs, self.extensions, self.edges = geometry(self.size)
        self.initial_count = len(self.board.history)
        self.opp_cell = None

    @property
    def last(self):
        if len(self.board.history) == self.initial_count:
            return self.opp_cell
        return self.board.history[-1]

    def copy(self):
        state = copy(self)
        state.board = self.board.copy()
        return state

    def legal_moves(self):
        return [divmod(cell, self.size) for cell in self.board.legal_moves()]

    def play(self, move, colour):
        x, y = move
        if not (0 <= x < self.size and 0 <= y < self.size):
            raise ValueError('Move outside the board')
        cell = x * self.size + y
        if self.board.cells[cell] != 0:
            raise ValueError('Cell already occupied')
        self.board.play(cell, self.COLOURS[colour])

    def won(self, colour):
        return self.board.winner() == self.COLOURS[colour]

    def undo(self, move):
        if (len(self.board.history) <= self.initial_count
                or move != divmod(self.last, self.size)):
            raise ValueError('Only the last simulated move can be undone')
        self.board.undo()

    def move_scores(self, player, mine=None, theirs=None):
        opponent = Colour.opposite(player)
        if mine is None:
            mine = Paths(self, player)
        if theirs is None:
            theirs = Paths(self, opponent)

        own = self.COLOURS[player]
        cells = self.board.cells
        rescue = repair(self, self.last, player)
        centre = (self.size - 1) / 2
        scores = {}
        if mine.distance == INFINITY or theirs.distance == INFINITY:
            return scores
        for i in mine.through:
            value = 2.0 / (1 + mine.through[i] - mine.distance)
            value += 2.0 / (1 + theirs.through[i] - theirs.distance)
            if i == rescue:
                value += 3
            adjacent = [cells[j] for j in self.board.neighbors[i]]
            if own in adjacent:
                value += 0.4
            if 3 - own in adjacent:
                value += 0.3
            for stone, a, b in self.extensions[i]:
                if cells[stone] == own and cells[a] == cells[b] == 0:
                    value += 0.85
            x, y = divmod(i, self.size)
            dx, dy = x - centre, y - centre
            value -= 0.06 * max(abs(dx), abs(dy), abs(dx + dy))
            scores[(x, y)] = value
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
        self.ranked = bool(self.untried) or winner is not None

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

    root_width = 12
    reply_width = 6

    def __init__(self, exploration=0.7, time_limit=0.5, max_iterations=500,
                 selection_policy=uct_select, final_policy=robust_child,
                 state_factory=BoardState, rng=None):
        self.exploration = exploration
        self.time_limit = time_limit
        self.max_iterations = max_iterations
        self.selection_policy = selection_policy
        self.final_policy = final_policy
        self.state_factory = state_factory
        self.rng = rng if rng is not None else random
        self.last_iterations = 0
        self.last_root = None

    def expand(self, node, state, player):
        index = self.rng.randrange(len(node.untried))
        move = node.untried[index]
        node.untried[index] = node.untried[-1]
        node.untried.pop()
        state.play(move, player)
        winner = player if state.won(player) else None
        child = Node(move, player, node, winner=winner)
        node.children.append(child)
        return child

    def rollout(self, state, player):
        return bridge_rollout(state, player, self.rng)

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
        while node.winner is None:
            if not node.ranked:
                node.untried = shortlist(state, player, self.reply_width)
                node.ranked = True
            if node.untried:
                node = self.expand(node, state, player)
                player = Colour.opposite(player)
                break
            if not node.children:
                break
            node = self.selection_policy(node, self.exploration)
            state.play(node.move, player)
            player = Colour.opposite(player)
        winner = node.winner or self.rollout(state, player)
        self.backpropagate(node, winner)

    def choose_move(self, board, colour, turn, opp_move=None):
        start = perf_counter()
        state = self.state_factory(board)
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
        move = self.final_policy(root).move if root.children else moves[0]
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
