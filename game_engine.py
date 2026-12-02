from __future__ import annotations

from copy import deepcopy
from time import perf_counter
from typing import Optional

from model import Arc, Game, Node


ALL_VALUES = set(range(1, 10))


class GameEngine:
    """
    Sudoku CSP engine.

    Variables: 81 cells.
    Domains: values 1..9.
    Binary constraint between peers: Xi != Xj.
    AC-3 is used for propagation; backtracking completes puzzles that AC-3
    cannot solve by itself.
    """

    def __init__(self, game: Game):
        self.game = game
        self.nodes = self._initialize_nodes(game.board)
        self.constraints = self.build_constraint_list()
        self.last_trace: list[str] = []

    @staticmethod
    def get_unique_neighbours(index: int) -> set[int]:
        if not 0 <= index < 81:
            raise ValueError("Cell index must be between 0 and 80.")

        row, col = divmod(index, 9)
        neighbours = set()

        for i in range(9):
            neighbours.add(row * 9 + i)
            neighbours.add(i * 9 + col)

        box_row = (row // 3) * 3
        box_col = (col // 3) * 3
        for r in range(box_row, box_row + 3):
            for c in range(box_col, box_col + 3):
                neighbours.add(r * 9 + c)

        neighbours.discard(index)
        return neighbours

    def _initialize_nodes(self, board: list[int]) -> list[Node]:
        nodes = []
        for index, value in enumerate(board):
            domain = {value} if value != 0 else set(ALL_VALUES)
            nodes.append(Node(domain=domain, index=index))
        for node in nodes:
            node.neighbours = self.get_unique_neighbours(node.index)
        return nodes

    def build_constraint_list(self) -> list[Arc]:
        """Build all directed arcs. There are (9*9) * (8+8+4) = 1620 arcs."""
        return [
            Arc(a=node.index, b=neighbour)
            for node in self.nodes
            for neighbour in sorted(node.neighbours)
        ]

    @staticmethod
    def revise(domains: list[set[int]], xi: int, xj: int) -> bool:
        """Remove x from Xi if no y in Xj supports the constraint x != y."""
        to_remove = {x for x in domains[xi]
                     if not any(x != y for y in domains[xj])}
        if to_remove:
            domains[xi].difference_update(to_remove)
            return True
        return False

    def ac3(self, domains: Optional[list[set[int]]] = None,
            initial_arcs: Optional[list[Arc]] = None,
            record: bool = False) -> bool:
        """
        Enforce arc consistency.
        Returns False if a domain becomes empty; otherwise True.
        The supplied domains are modified in place.
        """
        if domains is None:
            domains = [set(node.domain) for node in self.nodes]

        queue = list(initial_arcs if initial_arcs is not None else self.constraints)
        if record:
            self.last_trace = [f"AC-3 started with {len(queue)} directed arcs."]

        while queue:
            arc = queue.pop(0)
            if self.revise(domains, arc.a, arc.b):
                if record:
                    self.last_trace.append(
                        f"Revise X{arc.a} using X{arc.b}: domain(X{arc.a}) = "
                        f"{sorted(domains[arc.a])}"
                    )
                if not domains[arc.a]:
                    if record:
                        self.last_trace.append(
                            f"Contradiction: domain of X{arc.a} became empty."
                        )
                    return False

                # If Xi changed, every other neighbour must be reconsidered.
                for xk in self.nodes[arc.a].neighbours:
                    if xk != arc.b:
                        queue.append(Arc(xk, arc.a))

        if record:
            self.last_trace.append("AC-3 finished: all remaining arcs are consistent.")
        return True

    @staticmethod
    def _is_complete(domains: list[set[int]]) -> bool:
        return all(len(domain) == 1 for domain in domains)

    def _select_unassigned_variable(self, domains: list[set[int]]) -> int:
        """MRV: choose the unassigned cell with the smallest domain."""
        candidates = [i for i, d in enumerate(domains) if len(d) > 1]
        return min(candidates, key=lambda i: (len(domains[i]), i))

    def _backtrack(self, domains: list[set[int]]) -> Optional[list[set[int]]]:
        if any(len(d) == 0 for d in domains):
            return None
        if self._is_complete(domains):
            return domains

        index = self._select_unassigned_variable(domains)
        for value in sorted(domains[index]):
            branch = [set(d) for d in domains]
            branch[index] = {value}

            # Propagate the new assignment to its neighbours.
            arcs = [Arc(neighbour, index)
                    for neighbour in self.nodes[index].neighbours]
            if self.ac3(branch, arcs):
                result = self._backtrack(branch)
                if result is not None:
                    return result
        return None

    @staticmethod
    def _domains_to_board(domains: list[set[int]]) -> list[int]:
        return [next(iter(d)) if len(d) == 1 else 0 for d in domains]

    @staticmethod
    def _board_is_valid(board: list[int]) -> bool:
        """Check that all non-zero givens obey row, column and box rules."""
        for i, value in enumerate(board):
            if value == 0:
                continue
            row, col = divmod(i, 9)
            for j in range(9):
                if j != col and board[row * 9 + j] == value:
                    return False
                if j != row and board[j * 9 + col] == value:
                    return False

            br, bc = (row // 3) * 3, (col // 3) * 3
            for r in range(br, br + 3):
                for c in range(bc, bc + 3):
                    j = r * 9 + c
                    if j != i and board[j] == value:
                        return False
        return True

    def solve(self, board: Optional[list[int]] = None,
              record: bool = True) -> Optional[list[int]]:
        """
        Return a solved board, or None if the puzzle is invalid/unsolvable.
        The engine's original board is not modified.
        """
        puzzle = list(board if board is not None else self.game.board)
        if len(puzzle) != 81 or not self._board_is_valid(puzzle):
            if record:
                self.last_trace = ["Input puzzle is invalid: conflicting givens."]
            return None

        domains = self._initialize_domains(puzzle)
        if record:
            self.last_trace = ["Initial domains created from the input board."]

        if not self.ac3(domains, record=record):
            return None

        result = self._backtrack(domains)
        if result is None:
            if record:
                self.last_trace.append("Backtracking found no solution.")
            return None

        solved = self._domains_to_board(result)
        if record:
            self.last_trace.append("Puzzle solved successfully.")
        return solved

    def _initialize_domains(self, board: list[int]) -> list[set[int]]:
        return [{value} if value else set(ALL_VALUES) for value in board]

    def solve_with_time(self, board: Optional[list[int]] = None):
        start = perf_counter()
        solution = self.solve(board)
        elapsed = perf_counter() - start
        return solution, elapsed

    def validate_move(self, board: list[int], index: int, value: int) -> bool:
        """Check whether placing value at index conflicts with current entries."""
        if not (0 <= index < 81 and 1 <= value <= 9):
            return False
        candidate = list(board)
        candidate[index] = 0
        row, col = divmod(index, 9)

        if any(candidate[row * 9 + c] == value for c in range(9)):
            return False
        if any(candidate[r * 9 + col] == value for r in range(9)):
            return False

        br, bc = (row // 3) * 3, (col // 3) * 3
        for r in range(br, br + 3):
            for c in range(bc, bc + 3):
                if candidate[r * 9 + c] == value:
                    return False
        return True
