import tkinter as tk
from tkinter import messagebox, ttk
from time import perf_counter

from game_engine import GameEngine
from model import Game
from sudoku_generator import generate_puzzle


class SudokuGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Sudoku CSP Solver – AC-3 and Backtracking")
        self.root.resizable(False, False)

        self.entries = []
        self.given = set()
        self.status = tk.StringVar(value="Choose a mode or enter a Sudoku puzzle.")
        self._build_interface()

    def _build_interface(self):
        outer = ttk.Frame(self.root, padding=12)
        outer.grid(row=0, column=0)

        title = ttk.Label(outer, text="Sudoku CSP Solver",
                          font=("Arial", 18, "bold"))
        title.grid(row=0, column=0, columnspan=3, pady=(0, 10))

        controls = ttk.Frame(outer)
        controls.grid(row=1, column=0, columnspan=3, pady=5)

        ttk.Button(controls, text="Mode 1: Load sample",
                   command=self.load_sample).grid(row=0, column=0, padx=3)
        ttk.Button(controls, text="Mode 2: Clear board",
                   command=self.clear_board).grid(row=0, column=1, padx=3)
        ttk.Button(controls, text="Generate random",
                   command=self.generate).grid(row=0, column=2, padx=3)

        board_frame = ttk.Frame(outer)
        board_frame.grid(row=2, column=0, columnspan=3, pady=8)

        for r in range(9):
            row_entries = []
            for c in range(9):
                entry = tk.Entry(
                    board_frame, width=2, justify="center",
                    font=("Arial", 17),
                    validate="key",
                    validatecommand=(self.root.register(self._validate_character), "%P")
                )
                padx = (2, 5 if c % 3 == 2 else 2)
                pady = (2, 5 if r % 3 == 2 else 2)
                entry.grid(row=r, column=c, padx=padx, pady=pady, ipady=5)
                entry.bind("<KeyRelease>", self._check_live_move)
                row_entries.append(entry)
            self.entries.append(row_entries)

        actions = ttk.Frame(outer)
        actions.grid(row=3, column=0, columnspan=3, pady=5)

        ttk.Button(actions, text="Solve",
                   command=self.solve_board).grid(row=0, column=0, padx=3)
        ttk.Button(actions, text="Check board",
                   command=self.check_board).grid(row=0, column=1, padx=3)
        ttk.Button(actions, text="Show AC-3 log",
                   command=self.show_ac3_log).grid(row=0, column=2, padx=3)

        ttk.Label(outer, textvariable=self.status, wraplength=520).grid(
            row=4, column=0, columnspan=3, pady=8
        )
        self.load_sample()

    @staticmethod
    def _validate_character(proposed: str) -> bool:
        return proposed == "" or (len(proposed) == 1 and proposed in "123456789")

    def _read_board(self) -> list[int]:
        board = []
        for row in self.entries:
            for entry in row:
                value = entry.get().strip()
                board.append(int(value) if value else 0)
        return board

    def _write_board(self, board: list[int], givens=None):
        givens = set(givens or [])
        self.given = givens
        for i, value in enumerate(board):
            entry = self.entries[i // 9][i % 9]
            entry.delete(0, tk.END)
            if value:
                entry.insert(0, str(value))
            entry.config(fg="black" if i in givens else "blue")

    def load_sample(self):
        sample = [
            7, 9, 0, 0, 1, 3, 6, 0, 0,
            4, 0, 0, 0, 7, 0, 3, 0, 0,
            1, 0, 0, 2, 4, 0, 9, 7, 5,
            5, 0, 0, 6, 0, 0, 2, 0, 7,
            0, 7, 0, 0, 0, 1, 8, 0, 0,
            8, 0, 6, 9, 2, 0, 5, 0, 0,
            6, 0, 1, 0, 0, 2, 0, 5, 3,
            3, 0, 0, 0, 0, 0, 4, 0, 9,
            0, 2, 4, 0, 3, 5, 0, 0, 0
        ]
        self._write_board(sample, [i for i, v in enumerate(sample) if v])
        self.status.set("Sample puzzle loaded. Press Solve to watch the AI result.")

    def clear_board(self):
        self._write_board([0] * 81)
        self.status.set("Board cleared. Enter values from 1 to 9; leave blanks empty.")

    def generate(self):
        puzzle, _ = generate_puzzle("medium")
        self._write_board(puzzle, [i for i, v in enumerate(puzzle) if v])
        self.status.set("A randomly generated solvable puzzle has been loaded.")

    def _check_live_move(self, event):
        widget = event.widget
        try:
            row = int(widget.grid_info()["row"])
            col = int(widget.grid_info()["column"])
            value_text = widget.get().strip()
            if not value_text:
                widget.config(fg="blue")
                return
            value = int(value_text)
            board = self._read_board()
            index = row * 9 + col
            valid = GameEngine(Game(board)).validate_move(board, index, value)
            widget.config(fg="blue" if valid else "red")
            self.status.set("Move is valid." if valid else
                            "Conflict: this number already appears in its row, column, or box.")
        except (ValueError, KeyError):
            pass

    def check_board(self):
        board = self._read_board()
        if GameEngine(Game(board))._board_is_valid(board):
            self.status.set("No immediate row, column, or box conflicts found.")
            messagebox.showinfo("Board check", "The current entries satisfy Sudoku constraints.")
        else:
            self.status.set("The board contains conflicting fixed values.")
            messagebox.showerror("Board check", "There is a duplicate in a row, column, or 3×3 box.")

    def solve_board(self):
        board = self._read_board()
        engine = GameEngine(Game(board))
        start = perf_counter()
        solution = engine.solve(record=True)
        elapsed = perf_counter() - start

        if solution is None:
            self.status.set("No solution exists, or the given entries conflict.")
            messagebox.showerror("Cannot solve", "The puzzle is invalid or has no solution.")
            return

        givens = [i for i, v in enumerate(board) if v]
        self._write_board(solution, givens)
        self.status.set(f"Solved successfully in {elapsed:.6f} seconds using AC-3 + backtracking.")

    def show_ac3_log(self):
        board = self._read_board()
        engine = GameEngine(Game(board))
        domains = engine._initialize_domains(board)
        ok = engine.ac3(domains, record=True)

        window = tk.Toplevel(self.root)
        window.title("Arc Consistency – AC-3 trace")
        window.geometry("650x450")
        text = tk.Text(window, wrap="word", font=("Consolas", 10))
        scrollbar = ttk.Scrollbar(window, command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        text.insert("end", "\n".join(engine.last_trace))
        text.insert("end", f"\n\nAC-3 result: {'consistent' if ok else 'contradiction'}")
        text.config(state="disabled")


def run_gui():
    root = tk.Tk()
    SudokuGUI(root)
    root.mainloop()
