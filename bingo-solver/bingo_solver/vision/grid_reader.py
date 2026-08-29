"""Slices a rectified square card image into its 5x5 cells and OCRs each."""
from __future__ import annotations

from typing import Callable, Optional

import numpy as np

from ..boards.board import COLUMNS, COLUMN_RANGES, FREE_CELL, GRID_SIZE
from . import ocr


def slice_cells(square_image: np.ndarray, grid_size: int = GRID_SIZE):
    h, w = square_image.shape[:2]
    cell_h, cell_w = h // grid_size, w // grid_size
    rows = []
    for r in range(grid_size):
        row = []
        for c in range(grid_size):
            row.append(square_image[r * cell_h : (r + 1) * cell_h, c * cell_w : (c + 1) * cell_w])
        rows.append(row)
    return rows


class GridReader:
    """Reads a warped card image into a 5x5 number grid.

    `ocr_fn` is injectable so tests (and alternative OCR backends) don't
    need a real Tesseract install.
    """

    def __init__(
        self,
        ocr_fn: Optional[Callable[[np.ndarray], Optional[int]]] = None,
        max_unreadable_cells: int = 5,
    ):
        self.ocr_fn = ocr_fn or ocr.read_cell_number
        self.max_unreadable_cells = max_unreadable_cells

    def read_grid(self, square_image: np.ndarray):
        cells = slice_cells(square_image)
        grid: list[list[Optional[int]]] = []
        unreadable = 0
        for r, row in enumerate(cells):
            grid_row: list[Optional[int]] = []
            for c, cell in enumerate(row):
                if (r, c) == FREE_CELL:
                    grid_row.append(None)
                    continue
                number = self.ocr_fn(cell)
                if number is not None and number not in COLUMN_RANGES[COLUMNS[c]]:
                    # A misread digit (e.g. a dropped leading digit, or a
                    # smudge read as a stray '0') that lands outside this
                    # column's valid range can't be a real bingo number.
                    number = None
                if number is None:
                    unreadable += 1
                grid_row.append(number)
            grid.append(grid_row)
        if unreadable > self.max_unreadable_cells:
            return None
        return grid
