"""Generates synthetic bingo card frames so the whole pipeline (detection,
OCR, tracking, calling) can be developed and tested without a physical
camera or real cards.

This stands in for "point the camera at a table of bingo cards": each
generated card gets a random, valid set of B-I-N-G-O numbers, is rendered
as a card image, and one or more cards are composited onto a single frame
with a plain background between them, similar to a photo of cards laid out
on a table.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

import cv2
import numpy as np

from .boards.board import COLUMN_RANGES, COLUMNS, GRID_SIZE

Grid = list


def random_card_grid(rng: random.Random) -> Grid:
    """A valid bingo card: each column's 5 numbers drawn without repeats from
    its range, center cell left as the free space (None)."""
    grid: Grid = [[None] * GRID_SIZE for _ in range(GRID_SIZE)]
    for col, letter in enumerate(COLUMNS):
        numbers = rng.sample(list(COLUMN_RANGES[letter]), GRID_SIZE)
        for row in range(GRID_SIZE):
            grid[row][col] = numbers[row]
    grid[2][2] = None
    return grid


def render_card(grid: Grid, cell_size: int = 100, margin: int = 4, line_thickness: int = 3) -> np.ndarray:
    """Draw `grid` as a plain black-on-white 5x5 card image (no header row —
    BoardDetector locates the outer grid border itself). `margin` is kept
    small since BoardDetector locks onto the card's outer boundary as a
    stand-in for the grid boundary, matching real bingo cards where the
    printed grid fills almost the entire card."""
    size = cell_size * GRID_SIZE
    canvas = np.full((size + margin * 2, size + margin * 2, 3), 255, dtype=np.uint8)
    origin = margin
    for i in range(GRID_SIZE + 1):
        y = origin + i * cell_size
        cv2.line(canvas, (origin, y), (origin + size, y), (0, 0, 0), line_thickness)
        x = origin + i * cell_size
        cv2.line(canvas, (x, origin), (x, origin + size), (0, 0, 0), line_thickness)

    font = cv2.FONT_HERSHEY_SIMPLEX
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            value = grid[r][c]
            cx = origin + c * cell_size + cell_size // 2
            cy = origin + r * cell_size + cell_size // 2
            text = "FREE" if value is None else str(value)
            scale = 0.42 if value is None else 1.0 * (cell_size / 100)
            thickness = 1 if value is None else 2
            (tw, th), _ = cv2.getTextSize(text, font, scale, thickness)
            cv2.putText(
                canvas, text, (cx - tw // 2, cy + th // 2), font, scale, (0, 0, 0), thickness, cv2.LINE_AA
            )
    return canvas


def compose_frame(card_images: list[np.ndarray], gap: int = 60, bg_color=(190, 190, 190)) -> np.ndarray:
    """Place several card images side by side on a contrasting background,
    simulating a single camera frame containing multiple physical cards."""
    heights = [im.shape[0] for im in card_images]
    widths = [im.shape[1] for im in card_images]
    max_h = max(heights)
    total_w = sum(widths) + gap * (len(card_images) + 1)
    canvas = np.full((max_h + gap * 2, total_w, 3), bg_color, dtype=np.uint8)
    x = gap
    for im in card_images:
        h, w = im.shape[:2]
        y = gap + (max_h - h) // 2
        canvas[y : y + h, x : x + w] = im
        x += w + gap
    return canvas


@dataclass
class SyntheticDeck:
    frames: list[np.ndarray]
    grids: list[Grid]  # ground truth, in generation order, flattened across frames


def generate_deck(
    num_boards: int,
    boards_per_frame: int = 1,
    seed: int | None = None,
    cell_size: int = 100,
) -> SyntheticDeck:
    rng = random.Random(seed)
    grids = [random_card_grid(rng) for _ in range(num_boards)]
    card_images = [render_card(g, cell_size=cell_size) for g in grids]
    frames = [
        compose_frame(card_images[i : i + boards_per_frame])
        for i in range(0, num_boards, boards_per_frame)
    ]
    return SyntheticDeck(frames=frames, grids=grids)
