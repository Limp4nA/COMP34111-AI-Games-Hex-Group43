
from src.AgentBase import AgentBase
from src.Board import Board
from src.Colour import Colour
from src.Move import Move

class ToughAgent(AgentBase):
	def __init__(self, colour: Colour):
		super().__init__(colour)

	def make_move(self, turn: int, board: Board, opp_move: Move | None) -> Move: