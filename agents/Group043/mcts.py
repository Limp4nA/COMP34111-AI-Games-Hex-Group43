from math import log, sqrt
import random
from time import perf_counter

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


class Node:
    __slots__ = ('move', 'player', 'parent', 'children', 'untried',
                 'visits', 'wins', 'winner')

    def __init__(self, move, player, parent=None, legal_moves=(), winner=None):
        self.move = move
        self.player = player
        self.parent = parent
        self.children = []
        self.untried = list(legal_moves)
        self.visits = 0
        self.wins = 0
        self.winner = winner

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
    def __init__(self, exploration=0.7, time_limit=0.5, max_iterations=1500,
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
        child = Node(move, player, node,
                     () if winner else state.legal_moves(), winner)
        node.children.append(child)
        return child

    def rollout(self, state, player):
        moves = state.legal_moves()
        self.rng.shuffle(moves)
        other = Colour.opposite(player)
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
        while not node.winner and not node.untried and node.children:
            node = self.selection_policy(node, self.exploration)
            state.play(node.move, player)
            player = Colour.opposite(player)
        if not node.winner and node.untried:
            node = self.expand(node, state, player)
            player = Colour.opposite(player)
        winner = node.winner or self.rollout(state, player)
        self.backpropagate(node, winner)

    def choose_move(self, board, colour, turn, opp_move=None):
        start = perf_counter()
        state = self.state_factory(board).copy()
        moves = state.legal_moves()
        self.last_iterations = 0
        self.last_root = None
        if not moves:
            raise ValueError('No legal moves on a full board')
        if turn == 2 and colour == Colour.BLUE and opp_move is not None:
            centre = (board.size - 1) / 2
            dx, dy = opp_move.x - centre, opp_move.y - centre
            if max(abs(dx), abs(dy), abs(dx + dy)) <= board.size / 3:
                return Move(-1, -1)
        if len(moves) == 1:
            return Move(*moves[0])

        for move in moves:
            state.play(move, colour)
            won = state.won(colour)
            state.undo(move)
            if won:
                return Move(*move)
        opponent = Colour.opposite(colour)
        threats = []
        for move in moves:
            state.play(move, opponent)
            won = state.won(opponent)
            state.undo(move)
            if won:
                threats.append(move)
        if threats:
            return Move(*threats[0])

        root = Node(None, opponent, legal_moves=moves)
        self.last_root = root
        deadline = start + self.time_limit
        while (self.last_iterations < self.max_iterations
               and perf_counter() < deadline):
            self.iteration(root, state, colour)
            self.last_iterations += 1
        move = self.final_policy(root).move if root.children else self.rng.choice(moves)
        return Move(*move)
