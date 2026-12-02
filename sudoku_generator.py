import random

from game_engine import GameEngine
from model import Game


def generate_full_solution() -> list[int]:
    """Generate a complete valid Sudoku board using randomized backtracking."""
    board = [0] * 81

    def candidates(index: int) -> list[int]:
        row, col = divmod(index, 9)
        used = set(board[row * 9:(row + 1) * 9])
        used.update(board[r * 9 + col] for r in range(9))
        br, bc = (row // 3) * 3, (col // 3) * 3
        used.update(board[r * 9 + c]
                    for r in range(br, br + 3)
                    for c in range(bc, bc + 3))
        return list(set(range(1, 10)) - used)

    def fill() -> bool:
        empty = [i for i, value in enumerate(board) if value == 0]
        if not empty:
            return True

        # Choose the most constrained empty cell.
        index = min(empty, key=lambda i: len(candidates(i)))
        values = candidates(index)
        random.shuffle(values)

        for value in values:
            board[index] = value
            if fill():
                return True
            board[index] = 0
        return False

    fill()
    return board


def generate_puzzle(difficulty: str = "easy") -> tuple[list[int], list[int]]:
    """
    Return (puzzle, solution).
    Difficulty controls approximate number of clues, not a guaranteed
    human-solving difficulty rating.
    """
    clue_counts = {"easy": 40, "medium": 32, "hard": 26}
    if difficulty not in clue_counts:
        raise ValueError("Difficulty must be easy, medium, or hard.")

    solution = generate_full_solution()
    puzzle = solution.copy()
    remove_count = 81 - clue_counts[difficulty]
    positions = list(range(81))
    random.shuffle(positions)

    removed = 0
    for index in positions:
        if removed >= remove_count:
            break
        old = puzzle[index]
        puzzle[index] = 0

        # Keep only removals that leave at least one solution.
        # This check guarantees solvability, but does not guarantee uniqueness.
        if GameEngine(Game(puzzle)).solve(record=False) is not None:
            removed += 1
        else:
            puzzle[index] = old

    return puzzle, solution
