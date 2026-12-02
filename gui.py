import tkinter as tk
from tkinter import messagebox, ttk
from time import perf_counter
from queue import Queue, Empty
from threading import Thread, Semaphore

from game_engine import GameEngine
from model import Game
from sudoku_generator import generate_puzzle


class SudokuGUI:
    """Sudoku interface with recorded solving playback and event dependency tree."""

    def __init__(self, root):
        self.root = root
        self.root.title("Sudoku CSP Visualizer — AC-3 + Backtracking")
        self.root.geometry("1180x820")
        self.root.minsize(1050, 740)
        self.entries = []
        self.given = set()
        self.events = []
        self.current_step = -1
        self.playing = False
        self.after_id = None
        self.delay = tk.IntVar(value=450)
        self.status = tk.StringVar(value="Load a puzzle, then solve to inspect the AI steps.")
        self.step_text = tk.StringVar(value="No solving trace recorded yet.")
        self.event_queue = Queue()
        self.step_gate = None
        self.solve_thread = None
        self.solve_mode = None
        self.solve_started = None
        self.solve_engine = None
        self.solve_board_input = None
        self.solve_finished = False
        self._build_ui()
        self.load_sample()

    def _build_ui(self):
        shell = ttk.Frame(self.root, padding=12)
        shell.pack(fill="both", expand=True)
        header = ttk.Frame(shell)
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text="Sudoku CSP Visualizer", font=("Arial", 21, "bold")).pack(side="left")
        ttk.Label(header, text="AC-3  ·  MRV  ·  Backtracking", font=("Arial", 11)).pack(side="right")

        toolbar = ttk.Frame(shell)
        toolbar.pack(fill="x", pady=(0, 10))
        for label, fn in [("Load sample", self.load_sample), ("Clear", self.clear_board),
                          ("Generate puzzle", self.generate), ("Check board", self.check_board)]:
            ttk.Button(toolbar, text=label, command=fn).pack(side="left", padx=(0, 6))

        body = ttk.Frame(shell)
        body.pack(fill="both", expand=True)
        board_panel = ttk.LabelFrame(body, text="Sudoku board", padding=10)
        board_panel.pack(side="left", fill="y", padx=(0, 12))
        grid = ttk.Frame(board_panel)
        grid.pack()
        for r in range(9):
            row = []
            for c in range(9):
                e = tk.Entry(grid, width=2, justify="center", font=("Arial", 19, "bold"),
                             relief="solid", bd=1, validate="key",
                             validatecommand=(self.root.register(self._valid_char), "%P"))
                e.grid(row=r, column=c, padx=(2, 5 if c % 3 == 2 else 2),
                       pady=(2, 5 if r % 3 == 2 else 2), ipady=7)
                e.bind("<KeyRelease>", self._live_validate)
                row.append(e)
            self.entries.append(row)
        ttk.Label(board_panel, text="Black = given   Blue = AI-filled", font=("Arial", 9)).pack(pady=10)

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)
        actions = ttk.Frame(right)
        actions.pack(fill="x", pady=(0, 8))
        ttk.Button(actions, text="Step-by-step", command=self.start_step_mode).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="One-shot solve", command=self.start_one_shot).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="Show AC-3 log", command=self.show_ac3_log).pack(side="left")

        self.tabs = ttk.Notebook(right)
        self.tabs.pack(fill="both", expand=True)
        playback = ttk.Frame(self.tabs, padding=10)
        trace = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(playback, text="Step-by-step solving")
        self.tabs.add(trace, text="AC-3 / CSP text trace")
        self._build_playback(playback)
        self._build_trace(trace)
        ttk.Label(shell, textvariable=self.status, wraplength=1100).pack(fill="x", pady=(9, 0))

    def _build_playback(self, parent):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=(0, 8))
        self.prev_btn = ttk.Button(row, text="◀ Previous", command=self.previous, state="disabled")
        self.prev_btn.pack(side="left", padx=(0, 5))
        self.next_btn = ttk.Button(row, text="Next ▶", command=self.next, state="disabled")
        self.next_btn.pack(side="left", padx=5)
        self.play_btn = ttk.Button(row, text="Play", command=self.play, state="disabled")
        self.play_btn.pack(side="left", padx=5)
        self.pause_btn = ttk.Button(row, text="Pause", command=self.pause, state="disabled")
        self.pause_btn.pack(side="left", padx=5)
        ttk.Label(row, text="Delay (ms):").pack(side="left", padx=(18, 4))
        ttk.Spinbox(row, from_=100, to=2000, increment=100, textvariable=self.delay, width=6).pack(side="left")
        self.progress = ttk.Progressbar(parent, mode="determinate", maximum=1)
        self.progress.pack(fill="x", pady=(0, 8))
        ttk.Label(parent, textvariable=self.step_text, wraplength=700,
                  font=("Arial", 11)).pack(anchor="w", pady=(0, 12))
        ttk.Label(parent, text=(
            "Event colours\n\n"
            " GREEN   AC-3 removed unsupported values from a variable's domain.\n\n"
            " YELLOW   Backtracking selected a value as a search decision.\n\n"
            " RED   A branch failed and the solver backtracked (or found a contradiction).\n\n"
            " PURPLE   All variables have singleton domains: the solution was found.\n\n"
            "The board is a snapshot after each event. A blank cell can still have several "
            "possible values in its CSP domain."
        ), justify="left", wraplength=700).pack(anchor="w")

    def _build_trace(self, parent):
        ttk.Label(parent, text="AC-3 and backtracking execution trace",
                  font=("Arial", 12, "bold")).pack(anchor="w", pady=(0, 5))
        ttk.Label(parent, text=(
            "This is a written event trace, not a graphical tree. Each entry says what "
            "changed and why. The same trace is printed in the terminal when you solve."
        ), wraplength=720, justify="left").pack(anchor="w", pady=(0, 8))
        area = ttk.Frame(parent)
        area.pack(fill="both", expand=True)
        self.trace_text = tk.Text(area, wrap="word", font=("Consolas", 9),
                                  state="disabled", padx=8, pady=8)
        ybar = ttk.Scrollbar(area, orient="vertical", command=self.trace_text.yview)
        xbar = ttk.Scrollbar(area, orient="horizontal", command=self.trace_text.xview)
        self.trace_text.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.trace_text.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)
        self.trace_text.tag_configure("heading", font=("Consolas", 10, "bold"))

    def _set_trace_text(self, content):
        self.trace_text.configure(state="normal")
        self.trace_text.delete("1.0", "end")
        self.trace_text.insert("1.0", content)
        self.trace_text.configure(state="disabled")

    @staticmethod
    def _valid_char(s):
        return s == "" or (len(s) == 1 and s in "123456789")

    def _board(self):
        return [int(e.get()) if e.get().strip() else 0 for row in self.entries for e in row]

    def _put_board(self, board, givens=None, active=None):
        if givens is not None:
            self.given = set(givens)
        for i, value in enumerate(board):
            e = self.entries[i // 9][i % 9]
            e.delete(0, tk.END)
            if value:
                e.insert(0, str(value))
            e.config(fg="black" if i in self.given else "#1769aa",
                     bg="#fff0a6" if i == active else "white")

    def _reset_trace(self):
        self.pause()
        if self.step_gate is not None:
            self.step_gate.release()
        self.events = []
        self.current_step = -1
        self.step_text.set("No solving trace recorded yet.")
        self.progress.configure(maximum=1, value=0)
        for b in (self.prev_btn, self.next_btn, self.play_btn, self.pause_btn):
            b.configure(state="disabled")
        self._set_trace_text("Solve a puzzle to display the written AC-3 and backtracking trace.")

    def load_sample(self):
        sample = [7,9,0,0,1,3,6,0,0, 4,0,0,0,7,0,3,0,0, 1,0,0,2,4,0,9,7,5,
                  5,0,0,6,0,0,2,0,7, 0,7,0,0,0,1,8,0,0, 8,0,6,9,2,0,5,0,0,
                  6,0,1,0,0,2,0,5,3, 3,0,0,0,0,0,4,0,9, 0,2,4,0,3,5,0,0,0]
        self._reset_trace()
        self._put_board(sample, [i for i, v in enumerate(sample) if v])
        self.status.set("Sample puzzle loaded. Press Solve & record AI steps.")

    def clear_board(self):
        self._reset_trace()
        self._put_board([0] * 81, [])
        self.status.set("Board cleared. Enter values from 1 to 9.")

    def generate(self):
        self._reset_trace()
        puzzle, _ = generate_puzzle("medium")
        self._put_board(puzzle, [i for i, v in enumerate(puzzle) if v])
        self.status.set("Random solvable puzzle generated.")

    def _live_validate(self, event):
        try:
            r, c = int(event.widget.grid_info()["row"]), int(event.widget.grid_info()["column"])
            s = event.widget.get().strip()
            if not s:
                event.widget.config(fg="#1769aa", bg="white")
                return
            valid = GameEngine(Game(self._board())).validate_move(self._board(), r * 9 + c, int(s))
            event.widget.config(fg="#1769aa" if valid else "red")
        except (ValueError, KeyError):
            pass

    def check_board(self):
        if GameEngine(Game(self._board()))._board_is_valid(self._board()):
            messagebox.showinfo("Board check", "No duplicate values in any row, column, or box.")
        else:
            messagebox.showerror("Board check", "A duplicate exists in a row, column, or 3×3 box.")

    def _prepare_solve(self, mode):
        self.pause()
        board = self._board()
        self._reset_trace()
        self.solve_mode = mode
        self.solve_board_input = board
        self.solve_engine = GameEngine(Game(board))
        self.solve_started = perf_counter()
        self.solve_finished = False
        self.events = []
        self.current_step = -1
        self.given = {i for i, v in enumerate(board) if v}
        self._set_trace_text("SUDOKU CSP EXECUTION TRACE\n" + "=" * 72 + "\n")
        print("\nSUDOKU CSP EXECUTION TRACE", flush=True)
        print("=" * 72, flush=True)
        print("Notation: Xn = cell index; domains are remaining candidates; peer cells obey Xi != Xj.", flush=True)
        self.step_gate = Semaphore(0) if mode == "step" else None
        self.solve_engine.event_callback = self._on_solver_event
        self.next_btn.configure(state="normal" if mode == "step" else "disabled")
        self.prev_btn.configure(state="disabled")
        # Playback is available immediately in step mode. Play advances the
        # live solver; after completion it can replay the recorded snapshots.
        self.play_btn.configure(state="normal" if mode == "step" else "disabled")
        self.pause_btn.configure(state="normal" if mode == "step" else "disabled")
        self.status.set("Solving..." if mode == "one" else "Step-by-step mode: use Next for one event or Play for automatic execution.")
        self.tabs.select(0 if mode == "step" else 1)
        self.solve_thread = Thread(target=self._solver_worker, daemon=True)
        self.solve_thread.start()
        self.root.after(40, self._poll_solver_events)

    def start_step_mode(self):
        self._prepare_solve("step")

    def start_one_shot(self):
        self._prepare_solve("one")

    def _on_solver_event(self, event):
        # Called by the solver thread. In step mode, wait here until the user
        # explicitly advances, so the CSP search itself is paused between events.
        self.event_queue.put(("event", event))
        if self.solve_mode == "step" and self.step_gate is not None:
            self.step_gate.acquire()

    def _solver_worker(self):
        try:
            solution = self.solve_engine.solve(record=True)
            self.event_queue.put(("done", solution, perf_counter() - self.solve_started))
        except Exception as exc:
            self.event_queue.put(("error", repr(exc)))

    def _poll_solver_events(self):
        try:
            while True:
                item = self.event_queue.get_nowait()
                if item[0] == "event":
                    event = item[1]
                    self.events.append(event)
                    self._append_event_to_trace(event)
                    print(f"[{event['id']:03d}] {event['kind'].upper()}: {event['message']}", flush=True)
                    self._show_step(len(self.events) - 1)
                    if self.solve_mode == "step":
                        self.next_btn.configure(state="normal")
                        # In Play mode, wait until this event has arrived before
                        # releasing the solver for the following event.
                        if self.playing:
                            self.after_id = self.root.after(
                                max(100, self.delay.get()), self._release_next_solver_event
                            )
                elif item[0] == "done":
                    solution, elapsed = item[1], item[2]
                    self.solve_finished = True
                    self.next_btn.configure(state="disabled")
                    if solution is None:
                        self.status.set("No solution exists, or the given entries conflict.")
                        messagebox.showerror("Cannot solve", "The puzzle is invalid or has no solution.")
                    elif self.solve_mode == "one":
                        self._put_board(solution, self.given)
                        self._set_trace_text(self.solve_engine.format_event_tree())
                        print("\n" + self.solve_engine.format_event_tree() + "\n", flush=True)
                        self.status.set(f"Solved in {elapsed:.4f}s. {len(self.events)} events recorded.")
                    else:
                        self.status.set(f"Search finished in {elapsed:.4f}s. {len(self.events)} events recorded. Use Previous to review.")
                        self.play_btn.configure(state="normal")
                        self.pause_btn.configure(state="normal")
                elif item[0] == "error":
                    self.solve_finished = True
                    self.status.set("Solver error: " + item[1])
                    messagebox.showerror("Solver error", item[1])
        except Empty:
            pass
        if not self.solve_finished or not self.event_queue.empty():
            self.root.after(40, self._poll_solver_events)

    def _append_event_to_trace(self, event):
        parent = event.get("parent_id")
        indent = "  " if parent is not None else ""
        parent_text = f" [parent #{parent}]" if parent is not None else " [root]"
        line = f"{indent}[{event['id']:03d}] {event['kind'].upper()}{parent_text}\n{indent}    {event['message']}\n"
        self.trace_text.configure(state="normal")
        self.trace_text.insert("end", line)
        self.trace_text.see("end")
        self.trace_text.configure(state="disabled")

    def next(self):
        if self.solve_mode == "step" and self.step_gate is not None and not self.solve_finished:
            self.next_btn.configure(state="disabled")
            self.step_gate.release()
        elif self.current_step < len(self.events) - 1:
            self._show_step(self.current_step + 1)

    def _show_step(self, n):
        if not self.events:
            return
        n = max(0, min(n, len(self.events) - 1))
        ev = self.events[n]
        self.current_step = n
        self._put_board(ev["board"], self.given, ev.get("index"))
        self.progress.configure(value=n + 1)
        self.step_text.set(f"Step {n+1}/{len(self.events)}  |  {ev['kind'].upper()}  |  {ev['message']}")
        self.prev_btn.configure(state="normal" if n else "disabled")
        if self.solve_mode == "step" and not self.solve_finished:
            self.next_btn.configure(state="normal")
        else:
            self.next_btn.configure(state="normal" if n < len(self.events)-1 else "disabled")

    def next(self):
        # While the worker is running in step mode, Next releases exactly one
        # event from the solver. It does not merely move through old snapshots.
        if self.solve_mode == "step" and not self.solve_finished:
            if self.step_gate is not None:
                self.next_btn.configure(state="disabled")
                self.step_gate.release()
            return

        # Once solving has finished (or in one-shot mode), Next reviews the
        # events that have already been recorded.
        if self.current_step < len(self.events) - 1:
            self._show_step(self.current_step + 1)

    def _release_next_solver_event(self):
        self.after_id = None
        if self.playing and self.solve_mode == "step" and not self.solve_finished:
            if self.step_gate is not None:
                self.next_btn.configure(state="disabled")
                self.step_gate.release()

    def previous(self):
        self.pause()
        if self.current_step > 0:
            self._show_step(self.current_step - 1)

    def play(self):
        if self.solve_mode == "step" and not self.solve_finished:
            # Start/resume live execution. The worker is waiting at the event
            # gate; release exactly one event. The poller schedules subsequent
            # releases at the selected delay while self.playing remains True.
            if self.playing:
                return
            self.playing = True
            self.play_btn.configure(state="disabled")
            self.pause_btn.configure(state="normal")
            self._release_next_solver_event()
            return

        if not self.events:
            return
        self.playing = True
        self.play_btn.configure(state="disabled")
        self.pause_btn.configure(state="normal")
        if self.current_step >= len(self.events) - 1:
            self._show_step(0)
        self._tick()

    def _tick(self):
        if not self.playing:
            return
        if self.current_step >= len(self.events) - 1:
            self.pause()
            self.play_btn.configure(state="normal")
            return
        self._show_step(self.current_step + 1)
        self.after_id = self.root.after(max(100, self.delay.get()), self._tick)

    def pause(self):
        self.playing = False
        if self.after_id is not None:
            try:
                self.root.after_cancel(self.after_id)
            except tk.TclError:
                pass
            self.after_id = None
        # Keep Play/Pause controls available while a step-mode solve is active.
        if hasattr(self, "play_btn") and self.solve_mode == "step" and not self.solve_finished:
            self.play_btn.configure(state="normal")
            self.pause_btn.configure(state="normal")

    def show_ac3_log(self):
        engine = GameEngine(Game(self._board()))
        ok = engine.ac3(engine._initialize_domains(self._board()), record=True)
        win = tk.Toplevel(self.root)
        win.title("AC-3 revision log")
        win.geometry("760x520")
        txt = tk.Text(win, wrap="word", font=("Consolas", 10))
        bar = ttk.Scrollbar(win, command=txt.yview)
        txt.configure(yscrollcommand=bar.set)
        txt.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        txt.insert("end", "WHAT THIS LOG MEANS\n")
        txt.insert("end", "Each line is an AC-3 domain revision. Xi and Xj are Sudoku cells. "
                   "Because peer cells must be different (Xi != Xj), if Xj is fixed to v, "
                   "v is removed from Xi's domain. A domain is the set of candidates "
                   "still possible for that cell.\n\n")
        txt.insert("end", "AC-3 LOG\n")
        txt.insert("end", "\n".join(engine.last_trace))
        txt.insert("end", f"\n\nAC-3 result: {'arc-consistent' if ok else 'contradiction'}")
        txt.configure(state="disabled")



def run_gui():
    root = tk.Tk()
    SudokuGUI(root)
    root.mainloop()


if __name__ == "__main__":
    run_gui()
