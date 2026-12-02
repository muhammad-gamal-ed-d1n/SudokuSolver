from model import Game, Node, Arc
from typing import List, Tuple, Set

class GameEngine:
    def __init__(self, game: Game):
        self.game = game
        self.constraints: List[Tuple[Node]] = self.initialize_constraints(game)

    def initialize_constraints(self, game: Game):
        board: List[int] = game.board
        node_board: List[Node] = []

        # Fill node board
        for idx, num in enumerate(board):
            if num: # If num != zero: create a node.
                node: Node = Node(domain=[num], index=idx) # No need to assign neighbours at the moment.
                node_board.append(node)
            else:
                node: Node = Node(domain=[i for i in range(1, 10)], index=idx) # Assign with domain 1-9.
                node_board.append(node)

        # Get constraints.
        self.constraints = self.build_constraint_list(node_board)

        # TODO: run initial arc consistency check and determine whether the game can actually be solved.
        # If the game can't be solved this should raise an exception.

    def get_unique_neighbours(self, index: int) -> Set[int]:
        neighbours: Set[int] = []
        row: int = index // 9
        col: int = index % 9
        
        # Get row and column neighbours.
        for i in range(9):
            neighbours.add(row * 9 + i) # Add cell index in row.
            neighbours.add(i * 9 + col) # Add cell index in col.

        # Get neighbours in same square.
        box_row: int = (row // 3) * 3 
        box_col: int = (col // 3) * 3
        for r in range(box_row, box_row + 3):
            for c in range(box_col, box_col + 3):
                neighbours.add(r*9 + c)

        neighbours.remove(index) # Remove self.

        return neighbours


    # Guarantees no duplicates and includes directed arcs in both directions of the constraint.
    def build_constraint_list(self, nodes: List[Node]) -> List[Tuple[Arc, Arc]]:
        arcs: List[Tuple[Arc, Arc]] = []

        for node in nodes:
            for ineighbour in self.get_unique_neighbours(node.index):
                arcs.append((node, nodes[ineighbour]))

        return arcs # Should return (9*9) * (8+8+4) = 1620 constraints total.

    def ac3(self, csp: List[Arc]) -> bool:
        q: List[Arc] = csp

        while q:
            Ai: Node
            Aj: Node
            Ai, Aj = q.pop()

            if self.revise(Ai, Aj):
                if not len(Ai.domain): # If the domain is empty then we have failed.
                    return False

                for neighbour in Ai.neighbours:
                    q.append((neighbour, Ai)) # Since we have revised Ai then we must add its neighbours.

        return True


    def revise(self, Ai: Node, Aj: Node) -> bool:
        removed = False

        for x in Ai.domain:
            # If no value y in Aj.domain satisfies x then remove x.
            satisfied: bool = False
            for y in Aj.domain:
                if x != y:
                    satisfied = True
                    break

            # If the value was not satisfied remove it and set the removed flag.
            if not satisfied:
                Ai.domain.remove(x)
                removed = True

        return removed
