# Sudoku CSP Solver

## Requirements
- Python 3.10 or newer
- Tkinter (usually included with standard Python installations)

On Ubuntu/Xubuntu, if Tkinter is missing:
```bash
sudo apt install python3-tk
```

## Run
Open a terminal in this folder and execute:
```bash
python3 main.py
```

## GUI modes
- **Mode 1: Load sample** loads a predefined Sudoku puzzle.
- **Mode 2: Clear board** lets the user enter a puzzle manually.
- **Generate random** creates a randomized solvable puzzle.
- **Solve** runs AC-3 followed by backtracking.
- **Check board** checks for duplicate values in rows, columns, and boxes.
- **Show AC-3 log** displays domain reductions performed by AC-3.

## Algorithms
1. Build a CSP with 81 variables and domains {1,...,9}.
2. Connect each cell to its 20 row/column/box peers.
3. Enforce `Xi != Xj` with AC-3.
4. If propagation does not solve the puzzle, use recursive backtracking.
5. MRV selects the next variable with the smallest remaining domain.

## Important notes
- AC-3 enforces arc consistency; it does not guarantee that every Sudoku is solved without search.
- The generator guarantees that the returned puzzle has at least one solution. It does not currently guarantee a unique solution.
- The GUI validates immediate conflicts while typing. It does not prove that every locally valid move can lead to a complete solution.
