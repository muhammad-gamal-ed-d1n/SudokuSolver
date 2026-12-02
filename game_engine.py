from __future__ import annotations
from time import perf_counter
from typing import Callable
from typing import Optional
from model import Arc, Game, Node

ALL_VALUES = set(range(1, 10))


class GameEngine:
    """Sudoku CSP: 81 variables, domains 1..9, peer constraint Xi != Xj."""
    def __init__(self, game: Game):
        self.game = game
        self.nodes = self._initialize_nodes(game.board)
        self.constraints = self.build_constraint_list()
        self.last_trace: list[str] = []
        self.events: list[dict] = []
        self._last_event_for_var: dict[int, int] = {}
        self.event_callback: Optional[Callable[[dict], None]] = None

    def _record_event(self, kind, message, domains, index=None, value=None,
                      source=None, parent_id=None, details=None):
        event_id = len(self.events)
        event = {
            "id": event_id, "kind": kind, "message": message,
            "index": index, "value": value, "source": source,
            "parent_id": parent_id,
            "board": self._domains_to_board(domains),
            "domains": [sorted(d) for d in domains],
        }
        if details:
            event.update(details)
        self.events.append(event)
        if self.event_callback is not None:
            self.event_callback(event)
        return event_id

    def format_event_tree(self) -> str:
        """Return a readable, indented text trace of the recorded CSP events."""
        if not self.events:
            return "No CSP execution trace has been recorded."
        lines = [
            "SUDOKU CSP EXECUTION TRACE",
            "=" * 72,
            "Notation: Xn is cell index n (0..80); row/column are 1-based.",
            "AC-3 uses Xi != Xj for cells sharing a row, column, or 3x3 box.",
            "A domain is the set of values still possible for that cell.",
            "",
        ]
        depth_by_id = {}
        for event in self.events:
            parent = event.get("parent_id")
            depth = depth_by_id.get(parent, -1) + 1 if parent is not None else 0
            depth_by_id[event["id"]] = min(depth, 12)
            indent = "  " * depth_by_id[event["id"]]
            parent_label = f" [parent #{parent}]" if parent is not None else " [root]"
            lines.append(f"{indent}[{event['id']:03d}] {event['kind'].upper()}{parent_label}")
            lines.append(f"{indent}      {event['message']}")
        lines.extend(["", "=" * 72, f"Total recorded events: {len(self.events)}"])
        return "\n".join(lines)

    @staticmethod
    def get_unique_neighbours(index: int) -> set[int]:
        if not 0 <= index < 81:
            raise ValueError("Cell index must be between 0 and 80.")
        row, col = divmod(index, 9)
        neighbours = {row * 9 + i for i in range(9)}
        neighbours.update(i * 9 + col for i in range(9))
        br, bc = (row // 3) * 3, (col // 3) * 3
        neighbours.update(r * 9 + c for r in range(br, br + 3)
                          for c in range(bc, bc + 3))
        neighbours.discard(index)
        return neighbours

    def _initialize_nodes(self, board: list[int]) -> list[Node]:
        nodes = [Node(domain={v} if v else set(ALL_VALUES), index=i)
                 for i, v in enumerate(board)]
        for node in nodes:
            node.neighbours = self.get_unique_neighbours(node.index)
        return nodes

    def build_constraint_list(self) -> list[Arc]:
        return [Arc(node.index, neighbour) for node in self.nodes
                for neighbour in sorted(node.neighbours)]

    @staticmethod
    def revise(domains: list[set[int]], xi: int, xj: int) -> bool:
        removed = {x for x in domains[xi]
                   if not any(x != y for y in domains[xj])}
        if removed:
            domains[xi].difference_update(removed)
            return True
        return False

    def ac3(self, domains: Optional[list[set[int]]] = None,
            initial_arcs: Optional[list[Arc]] = None,
            record: bool = False) -> bool:
        if domains is None:
            domains = [set(n.domain) for n in self.nodes]
        queue = list(initial_arcs if initial_arcs is not None else self.constraints)
        if record:
            self.last_trace.extend([
                f"AC-3 START: {len(queue)} directed arcs are queued for this propagation.",
                "Constraint for every peer pair: Xi != Xj (same row, column, or box).",
                "A value v is removed from Xi only when Xj's domain is exactly {v}; "
                "then Xi has no supporting value in Xj for Xi != Xj.",
            ])
        while queue:
            arc = queue.pop(0)
            before = sorted(domains[arc.a])
            source_domain = sorted(domains[arc.b])
            if self.revise(domains, arc.a, arc.b):
                after = sorted(domains[arc.a])
                removed = sorted(set(before) - set(after))
                row_a, col_a = divmod(arc.a, 9)
                row_b, col_b = divmod(arc.b, 9)
                explanation = (
                    f"Revise X{arc.a} (r{row_a+1},c{col_a+1}) against "
                    f"X{arc.b} (r{row_b+1},c{col_b+1}): "
                    f"domain {before} -> {after}; removed {removed}. "
                    f"Reason: X{arc.b} has domain {source_domain}, so the "
                    f"Xi != Xj constraint rules out the removed value(s)."
                )
                if record:
                    self.last_trace.append(explanation)
                    parent = self._last_event_for_var.get(arc.b, 0)
                    event_id = self._record_event(
                        "revise", explanation, domains, index=arc.a,
                        source=arc.b, parent_id=parent,
                        details={"before_domain": before, "after_domain": after,
                                 "removed": removed, "source_domain": source_domain}
                    )
                    self._last_event_for_var[arc.a] = event_id
                if not domains[arc.a]:
                    if record:
                        msg = f"CONTRADICTION: X{arc.a}'s domain is empty; this branch cannot work."
                        self.last_trace.append(msg)
                        self._record_event("contradiction", msg, domains,
                                           index=arc.a,
                                           parent_id=self._last_event_for_var.get(arc.a, 0))
                    return False
                for xk in sorted(self.nodes[arc.a].neighbours):
                    if xk != arc.b:
                        queue.append(Arc(xk, arc.a))
        if record:
            self.last_trace.append("AC-3 END: queue empty; all arcs are arc-consistent.")
        return True

    @staticmethod
    def _is_complete(domains):
        return all(len(d) == 1 for d in domains)

    def _select_unassigned_variable(self, domains):
        candidates = [i for i, d in enumerate(domains) if len(d) > 1]
        return min(candidates, key=lambda i: (len(domains[i]), i))

    def _backtrack(self, domains, parent_event=0):
        if any(len(d) == 0 for d in domains):
            return None
        if self._is_complete(domains):
            if self.events:
                self._record_event("solved", "All 81 variables have singleton domains: solution found.",
                                   domains, parent_id=parent_event)
                self.last_trace.append("SOLUTION: all 81 variables have singleton domains.")
            return domains

        index = self._select_unassigned_variable(domains)
        for value in sorted(domains[index]):
            branch = [set(d) for d in domains]
            branch[index] = {value}
            message = (f"Decision: assign {value} to X{index} "
                       f"(row {index // 9 + 1}, column {index % 9 + 1}).")
            decision_id = (self._record_event("decision", message, branch,
                                              index=index, value=value,
                                              parent_id=parent_event)
                           if self.events else parent_event)
            if self.events:
                self.last_trace.append(message)

            # Causal links are branch-local; don't let failed branch reductions
            # become parents of events in a later alternative branch.
            previous_causes = dict(self._last_event_for_var)
            if self.events:
                self._last_event_for_var[index] = decision_id

            arcs = [Arc(n, index) for n in sorted(self.nodes[index].neighbours)]
            if self.ac3(branch, arcs, record=bool(self.events)):
                result = self._backtrack(branch, decision_id)
                if result is not None:
                    return result

            if self.events:
                msg = f"Backtrack: value {value} at X{index} did not lead to a solution."
                self._record_event("backtrack", msg, domains, index=index,
                                   value=value, parent_id=decision_id)
                self.last_trace.append(msg)
            self._last_event_for_var = previous_causes
        return None

    @staticmethod
    def _domains_to_board(domains):
        return [next(iter(d)) if len(d) == 1 else 0 for d in domains]

    @staticmethod
    def _board_is_valid(board: list[int]) -> bool:
        if len(board) != 81 or any(not isinstance(v, int) or not 0 <= v <= 9 for v in board):
            return False
        for i, value in enumerate(board):
            if value == 0:
                continue
            row, col = divmod(i, 9)
            if any(board[row * 9 + c] == value for c in range(9) if c != col):
                return False
            if any(board[r * 9 + col] == value for r in range(9) if r != row):
                return False
            br, bc = (row // 3) * 3, (col // 3) * 3
            for r in range(br, br + 3):
                for c in range(bc, bc + 3):
                    j = r * 9 + c
                    if j != i and board[j] == value:
                        return False
        return True

    def _initialize_domains(self, board):
        return [{v} if v else set(ALL_VALUES) for v in board]

    def solve(self, board: Optional[list[int]] = None, record: bool = True):
        puzzle = list(board if board is not None else self.game.board)
        self.events = []
        self._last_event_for_var = {}
        if not self._board_is_valid(puzzle):
            if record:
                self.last_trace = ["Input puzzle is invalid: conflicting givens."]
            return None
        domains = self._initialize_domains(puzzle)
        if record:
            self.last_trace = ["Initial domains created from the input board."]
            self._record_event("start", "Initial board and domains.", domains)
        if not self.ac3(domains, record=record):
            return None
        result = self._backtrack(domains, 0)
        if result is None:
            if record:
                self.last_trace.append("Backtracking found no solution.")
            return None
        if record:
            self.last_trace.append("Puzzle solved successfully.")
        return self._domains_to_board(result)

    def solve_with_time(self, board: Optional[list[int]] = None):
        start = perf_counter()
        solution = self.solve(board)
        return solution, perf_counter() - start

    def validate_move(self, board: list[int], index: int, value: int) -> bool:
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
        return not any(candidate[r * 9 + c] == value
                       for r in range(br, br + 3) for c in range(bc, bc + 3))
