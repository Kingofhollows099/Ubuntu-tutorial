"""Bingo board data model.

A standard 75-ball bingo card is a 5x5 grid. Each column draws from a fixed
number range and is headed by a letter of B-I-N-G-O; the center cell (row 2,
col 2, zero-indexed) is a free space that starts pre-marked.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

COLUMNS = ("B", "I", "N", "G", "O")

COLUMN_RANGES = {
    "B": range(1, 16),
    "I": range(16, 31),
    "N": range(31, 46),
    "G": range(46, 61),
    "O": range(61, 76),
}

# (row, col) of the free space, zero-indexed.
FREE_CELL = (2, 2)

GRID_SIZE = 5


def letter_for_number(number: int) -> str:
    """Return the B/I/N/G/O column letter a called number belongs to."""
    for letter, rng in COLUMN_RANGES.items():
        if number in rng:
            return letter
    raise ValueError(f"{number} is not a valid bingo number (must be 1-75)")


def parse_call(text: str) -> int:
    """Parse a called combo like 'B7', 'b-7', or 'B 07' into its number.

    Validates that the letter matches the number's actual column.
    """
    cleaned = text.strip().upper().replace("-", "").replace(" ", "")
    if not cleaned:
        raise ValueError("Empty call")
    letter, digits = cleaned[0], cleaned[1:]
    if letter not in COLUMN_RANGES:
        raise ValueError(f"Unknown bingo letter '{letter}' (expected one of {', '.join(COLUMNS)})")
    if not digits.isdigit():
        raise ValueError(f"Missing/invalid number in call '{text}'")
    number = int(digits)
    if number not in COLUMN_RANGES[letter]:
        lo, hi = COLUMN_RANGES[letter].start, COLUMN_RANGES[letter].stop - 1
        raise ValueError(f"{number} is not in column {letter}'s range ({lo}-{hi})")
    return number


Grid = list  # list[list[Optional[int]]], 5x5, None permitted only at FREE_CELL


@dataclass
class Board:
    """A single tracked bingo card."""

    board_id: str
    grid: Grid
    marked: set = field(default_factory=set)
    fingerprint: frozenset = field(default_factory=frozenset)
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    frames_seen: int = 1

    def __post_init__(self) -> None:
        self.marked.add(FREE_CELL)

    def mark_number(self, number: int) -> bool:
        """Mark `number` if present on this card. Returns True if newly marked."""
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                if self.grid[r][c] == number:
                    if (r, c) in self.marked:
                        return False
                    self.marked.add((r, c))
                    return True
        return False

    def is_marked(self, row: int, col: int) -> bool:
        return (row, col) in self.marked

    def touch(self) -> None:
        self.last_seen = time.time()
        self.frames_seen += 1

    def numbers(self) -> list[int]:
        return [n for row in self.grid for n in row if n is not None]

    def marked_count(self) -> int:
        return len(self.marked)

    def cells_needed(self, mask) -> list[tuple[int, int]]:
        """Cells in `mask` (5x5 bool grid) that are not yet marked."""
        return [
            (r, c)
            for r in range(GRID_SIZE)
            for c in range(GRID_SIZE)
            if mask[r][c] and (r, c) not in self.marked
        ]

    @staticmethod
    def fingerprint_for(grid: Grid) -> frozenset:
        return frozenset(n for row in grid for n in row if n is not None)
