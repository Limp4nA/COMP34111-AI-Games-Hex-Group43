import math
from src.AgentBase import AgentBase
from src.Board import Board
from src.Colour import Colour
from src.Move import Move

from agents.Group043.evaluation import EMPTY, RED, BLUE, to_grid, empty_cells, has_won, shortest_path_score

WIN_SCORE = 100000
class AlphaBetaAgent(AgentBase):
    DEPTH = 2
    evaluate = staticmethod(shortest_path_score)

    def __init__(self, colour: Colour):
        super().__init__(colour)
        self.nodes = 0  # amount of nodes looked at during this turn

    def alphabeta(self, grid, depth, alpha, beta, maximizing, player):
        self.nodes += 1
        opp = 3 - player

        # check if someone has won
        if has_won(grid, player):
            return WIN_SCORE
        if has_won(grid, opp):
            return -WIN_SCORE

        if depth == 0:
            return self.evaluate(grid,player)

        if maximizing:  # if players turn pick the highest score
            best = -math.inf
            for x, y in empty_cells(grid):
                grid[x][y] = player
                score = self.alphabeta(grid, depth - 1, alpha, beta, False, player)
                grid[x][y] = EMPTY
                best = max(best, score)
                alpha = max(alpha, best)
                if alpha >= beta:
                    break # there is already a existing better option
            return best
        else:  # if oppositions turn pick the minimum score
            best = math.inf
            for x, y in empty_cells(grid):
                grid[x][y] = opp
                score = self.alphabeta(grid, depth - 1, alpha, beta, True, player)
                grid[x][y] = EMPTY
                best = min(best, score)
                beta = min(beta, best)
                if beta <= alpha:
                    break
            return best


    def make_move(self, turn: int, board: Board, opp_move: Move | None) -> Move:
        grid = to_grid(board)

        #  check which colour we are
        if self.colour == Colour.RED:
            p_colour = RED
        else:
            p_colour = BLUE
        self.nodes = 0

        best_move = None
        best_score = -math.inf

        for x, y in empty_cells(grid):
            grid[x][y] = p_colour
            score = self.alphabeta(grid, self.DEPTH - 1, best_score, math.inf, False, p_colour)  # evaluate the move
            grid[x][y] = EMPTY
            if score > best_score:
                best_move = (x, y)
                best_score = score

        return Move(best_move[0], best_move[1])