import random

SIZE = 11

# directions to the 6 neighboring cells
DIRECTIONS = [(-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0)]

# extra nodes for the edges
RED_TOP = 121
RED_BOTTOM = 122
BLUE_LEFT = 123
BLUE_RIGHT = 124


class Board:

    def __init__(self):

        # 0 is empty 1 is red 2 is blue
        # cell index is row * SIZE + col

        self.cells = [0] * (SIZE * SIZE)
        self.history = []
        self.parent = []

        for i in range(SIZE * SIZE + 4):
            self.parent.append(i)

        # calculate neighbors at start

        self.neighbors = []
        for cell in range(SIZE * SIZE):
            row = cell // SIZE
            col = cell % SIZE
            cell_neighbors = []
            for direction in DIRECTIONS:
                new_row = row + direction[0]
                new_col = col + direction[1]
                if 0 <= new_row < SIZE and 0 <= new_col < SIZE:
                    cell_neighbors.append(new_row * SIZE + new_col)
            self.neighbors.append(cell_neighbors)

    def find(self, x):

        while self.parent[x] != x:
            # path halving
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):

        root_a = self.find(a)
        root_b = self.find(b)
        if root_a != root_b:
            self.parent[root_a] = root_b

    def connect(self, cell):

        color = self.cells[cell]
        for neighbor in self.neighbors[cell]:
            if self.cells[neighbor] == color:
                self.union(cell, neighbor)

        row = cell // SIZE
        col = cell % SIZE

        if color == 1:
            if row == 0:
                self.union(cell, RED_TOP)
            if row == SIZE - 1:
                self.union(cell, RED_BOTTOM)
        else:
            if col == 0:
                self.union(cell, BLUE_LEFT)
            if col == SIZE - 1:
                self.union(cell, BLUE_RIGHT)

    def play(self, cell, color):

        assert self.cells[cell] == 0, "cell already taken"
        self.cells[cell] = color
        self.history.append(cell)
        self.connect(cell)

    def undo(self):

        last_cell = self.history.pop()

        self.cells[last_cell] = 0
        
        self.parent = []
        for i in range(SIZE * SIZE + 4):
            self.parent.append(i)
        for cell in self.history:
            self.connect(cell)

    def legal_moves(self):

        moves = []
        for cell in range(SIZE * SIZE):
            if self.cells[cell] == 0:
                moves.append(cell)

        return moves

    def winner(self):

        if self.find(RED_TOP) == self.find(RED_BOTTOM):
            return 1
        if self.find(BLUE_LEFT) == self.find(BLUE_RIGHT):
            return 2

        return 0

    def copy(self):

        new_board = Board.__new__(Board)
        new_board.neighbors = self.neighbors
        new_board.cells = self.cells[:]
        new_board.history = self.history[:]
        new_board.parent = self.parent[:]

        return new_board

    def rollout(self, color):

        # play random moves on a copy until the board isfull
        board = self.copy()
        moves = board.legal_moves()
        random.shuffle(moves)

        for cell in moves:
            board.play(cell, color)

            if color == 1:
                color = 2
            else:
                color = 1

        return board.winner()
