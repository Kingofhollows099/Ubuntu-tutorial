"""Win-pattern definitions for 5x5 bingo cards.

Each pattern is a 5x5 grid of booleans (row-major) marking the cells that
must all be daubed for that pattern to be satisfied. Patterns are grouped
into named "game modes" that the caller can switch between (most halls play
"any line", but four corners / blackout / letter-X rounds are common too).
"""
from __future__ import annotations

from ..boards.board import GRID_SIZE, COLUMNS


def _mask(cells) -> list[list[bool]]:
    grid = [[False] * GRID_SIZE for _ in range(GRID_SIZE)]
    for r, c in cells:
        grid[r][c] = True
    return grid


ROW_PATTERNS = {f"row-{r + 1}": _mask([(r, c) for c in range(GRID_SIZE)]) for r in range(GRID_SIZE)}

COLUMN_PATTERNS = {
    f"col-{COLUMNS[c]}": _mask([(r, c) for r in range(GRID_SIZE)]) for c in range(GRID_SIZE)
}

DIAGONAL_PATTERNS = {
    "diagonal-tl-br": _mask([(i, i) for i in range(GRID_SIZE)]),
    "diagonal-tr-bl": _mask([(i, GRID_SIZE - 1 - i) for i in range(GRID_SIZE)]),
}

FOUR_CORNERS = {"four-corners": _mask([(0, 0), (0, 4), (4, 0), (4, 4)])}

BLACKOUT = {"blackout": _mask([(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE)])}

LETTER_X = {
    "letter-x": _mask(
        [(i, i) for i in range(GRID_SIZE)] + [(i, GRID_SIZE - 1 - i) for i in range(GRID_SIZE)]
    )
}

POSTAGE_STAMP = {"postage-stamp": _mask([(0, 0), (0, 1), (1, 0), (1, 1)])}

STANDARD_LINE_PATTERNS = {**ROW_PATTERNS, **COLUMN_PATTERNS, **DIAGONAL_PATTERNS}

ALL_PATTERNS = {
    **STANDARD_LINE_PATTERNS,
    **FOUR_CORNERS,
    **BLACKOUT,
    **LETTER_X,
    **POSTAGE_STAMP,
}

# Named game modes selectable from the CLI (`pattern <name>`).
PATTERN_GROUPS = {
    "any-line": list(STANDARD_LINE_PATTERNS),
    "four-corners": list(FOUR_CORNERS),
    "blackout": list(BLACKOUT),
    "letter-x": list(LETTER_X),
    "postage-stamp": list(POSTAGE_STAMP),
}


def pattern_satisfied(board, mask) -> bool:
    return all(
        board.is_marked(r, c)
        for r in range(GRID_SIZE)
        for c in range(GRID_SIZE)
        if mask[r][c]
    )
