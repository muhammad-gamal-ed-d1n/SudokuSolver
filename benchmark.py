from time import perf_counter

from game_engine import GameEngine
from model import Game
from sudoku_generator import generate_puzzle


def main():
    print(f"{'Difficulty':<12} {'Clues':<8} {'Solved':<10} {'Time (s)':<12}")
    print("-" * 44)

    for difficulty in ("easy", "medium", "hard"):
        puzzle, _ = generate_puzzle(difficulty)
        engine = GameEngine(Game(puzzle))

        start = perf_counter()
        solution = engine.solve(record=False)
        elapsed = perf_counter() - start

        print(f"{difficulty:<12} {sum(v != 0 for v in puzzle):<8} "
              f"{str(solution is not None):<10} {elapsed:<12.6f}")


if __name__ == "__main__":
    main()
