"""Locates a bingo card's own printed 5x5 grid lines within its (possibly
taller) card image, so a colored header band, logo, or serial/catalog
number printed above the numbers grid gets excluded before slicing into
cells — rather than assuming the card's outer boundary *is* the grid.

The technique: extract long straight strokes (the grid lines) while
discarding short ones (digits, letters, logos) via directional morphological
opening, then find the run of lines that repeats at a consistent spacing —
that run is the 5x5 grid; anything else (a header's own top/bottom edges,
stray marks) shows up as isolated, non-repeating lines and is ignored.
"""
from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from ..boards.board import GRID_SIZE

_REQUIRED_LINES = GRID_SIZE + 1  # 6 dividers bound 5 rows/columns
_SPACING_TOLERANCE = 0.25  # allowed fractional deviation between consecutive gaps


def _extract_line_mask(gray: np.ndarray, orientation: str) -> np.ndarray:
    """Binary mask keeping only long strokes of the given orientation."""
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 10
    )
    h, w = gray.shape
    if orientation == "horizontal":
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(w // 12, 5), 1))
    else:
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(h // 12, 5)))
    return cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)


def _cluster_positions(mask: np.ndarray, axis: int) -> list[int]:
    """Sum `mask` along `axis` and collapse each contiguous run of strongly
    lit positions into a single coordinate (a line has a few pixels of
    thickness, but should count as one divider)."""
    profile = mask.sum(axis=axis).astype(np.float64)
    if profile.max() <= 0:
        return []
    hits = np.where(profile > profile.max() * 0.4)[0]
    if len(hits) == 0:
        return []
    clusters = []
    run = [int(hits[0])]
    for h in hits[1:]:
        if h - run[-1] <= 3:
            run.append(int(h))
        else:
            clusters.append(round(sum(run) / len(run)))
            run = [int(h)]
    clusters.append(round(sum(run) / len(run)))
    return clusters


def _most_regular_run(positions: list[int]) -> Optional[list[int]]:
    """Among detected line positions (sorted), return the longest run of
    consecutive entries spaced at a near-constant interval, requiring at
    least `_REQUIRED_LINES` of them — i.e. the actual repeating grid,
    ignoring isolated lines from a header band or card edge."""
    if len(positions) < _REQUIRED_LINES:
        return None
    positions = sorted(positions)
    best: Optional[list[int]] = None
    n = len(positions)
    for start in range(n):
        run = [positions[start]]
        for i in range(start + 1, n):
            gap = positions[i] - run[-1]
            if len(run) == 1:
                run.append(positions[i])
                continue
            avg_gap = (run[-1] - run[0]) / (len(run) - 1)
            if abs(gap - avg_gap) <= _SPACING_TOLERANCE * avg_gap:
                run.append(positions[i])
            else:
                break
        if len(run) >= _REQUIRED_LINES and (best is None or len(run) > len(best)):
            best = run
    if best is None:
        return None
    return best[-_REQUIRED_LINES:]  # the tightest/bottom-most matching run of exactly 6


def find_grid_bounds(card_image: np.ndarray) -> Optional[tuple[int, int, int, int]]:
    """Return (top, bottom, left, right) pixel bounds of the 5x5 number
    grid within `card_image`, or None if a confident grid wasn't found."""
    gray = cv2.cvtColor(card_image, cv2.COLOR_BGR2GRAY) if card_image.ndim == 3 else card_image
    row_positions = _cluster_positions(_extract_line_mask(gray, "horizontal"), axis=1)
    col_positions = _cluster_positions(_extract_line_mask(gray, "vertical"), axis=0)
    rows = _most_regular_run(row_positions)
    cols = _most_regular_run(col_positions)
    if rows is None or cols is None:
        return None
    return rows[0], rows[-1], cols[0], cols[-1]


def extract_grid(card_image: np.ndarray, output_size: int = 500) -> np.ndarray:
    """Crop `card_image` down to just its 5x5 number grid and resize to a
    canonical square for slicing. Falls back to the whole image untouched
    if no confident set of gridlines is found (e.g. a header-less card
    whose outer boundary already *is* the grid)."""
    bounds = find_grid_bounds(card_image)
    if bounds is not None:
        top, bottom, left, right = bounds
        cropped = card_image[top:bottom, left:right]
        if cropped.size == 0:
            cropped = card_image
    else:
        cropped = card_image
    return cv2.resize(cropped, (output_size, output_size), interpolation=cv2.INTER_CUBIC)
