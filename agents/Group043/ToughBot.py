from src.AgentBase import AgentBase
from src.Board import Board
from src.Colour import Colour
from src.Move import Move
from agents.Group043.mcts import MCTS


class ToughBot(AgentBase):
    def __init__(self, colour: Colour):
        super().__init__(colour)
        self.mcts = MCTS()

    def make_move(self, turn: int, board: Board, opp_move: Move | None) -> Move:
        return self.mcts.choose_move(board, self.colour, turn, opp_move)


ToughAgent = ToughBot
