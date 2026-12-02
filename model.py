from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


@dataclass(frozen=True)
class Cell:
    """Position of one Sudoku cell. Index is in the range 0..80."""
    index: int

    @property
    def row(self) -> int:
        return self.index // 9

    @property
    def col(self) -> int:
        return self.index % 9

    @property
    def square(self) -> int:
        return (self.row // 3) * 3 + (self.col // 3)


@dataclass(eq=False)
class Node:
    """CSP variable representing one Sudoku cell."""
    domain: set[int]
    index: int
    neighbours: set[int] = field(default_factory=set)

    @property
    def cell(self) -> Cell:
        return Cell(self.index)


@dataclass(frozen=True)
class Arc:
    """Directed constraint: revise a using b."""
    a: int
    b: int


class Game:
    """Sudoku game state. Empty cells are represented by zero."""
    def __init__(self, board: Iterable[int]):
        self.board = list(board)
        if len(self.board) != 81:
            raise ValueError("A Sudoku board must contain exactly 81 values.")
        if any(not isinstance(v, int) or v < 0 or v > 9 for v in self.board):
            raise ValueError("Board values must be integers from 0 to 9.")
