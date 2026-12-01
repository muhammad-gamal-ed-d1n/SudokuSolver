from typing import List, Set

'''
    Game:
        Data structure representing the game state.
'''
class Game:
    def __init__(self, board: List[int]):
        self.board = board # 1D board for computational speed. Values 1-9 should be specified, empty cells = 0.

'''
    Node:
        This is the data structure which the AC-3 algorithm will operate on.
'''
class Node:
    def __init__(self, domain: List[int], index: int, neighbours: List[Node] = None):
        self.domain: Set[int] = domain
        self.neighbours: Set[Node] = neighbours if neighbours is not None else set() # Should include nodes on the same row, column, and block.
        self.cell: Cell = Cell(index)

'''
    Arc:
        Represents constraints between nodes.
'''
class Arc:
    def __init__(self, a: Node, b: Node): # Arc direction from a -> b.
        self.a: Node = a
        self.b: Node = b

'''
    Cell:
        Represents a node's position on the board.
'''
class Cell:
    def __init__(self, index: int):
        self.index = index
        self.row: int = index // 9
        self.col: int = index % 9
        self.square: int = self.get_square(index)

    def get_square(self, index: int):
        row: int = (index // 9) // 3 # Row of 3x3 square.
        col: int = (index % 9) // 3 # Col of 3x3 square.

        return row * 3 + col