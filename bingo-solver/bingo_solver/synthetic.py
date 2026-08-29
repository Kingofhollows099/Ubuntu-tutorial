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


def render_card(
    grid: Grid,
    cell_size: int = 100,
    margin: int = 4,
    line_thickness: int = 3,
    header: bool = False,
    header_color: tuple[int, int, int] = (200, 130, 40),
    serial: str | None = None,
    rng: random.Random | None = None,
) -> np.ndarray:
    """Draw `grid` as a black-on-white 5x5 card image. `margin` is kept
    small since BoardDetector locks onto the card's outer boundary as a
    stand-in for the grid boundary, matching real bingo cards where the
    printed grid fills almost the entire card.

    With `header=True`, adds a colored "BINGO" title band and a small
    serial number above the grid — matching real printed cards, where the
    actual numbers grid is *not* the whole card image. BoardDetector's
    grid-line extraction is what's responsible for locating and cropping
    to just the grid past this header.
    """
    size = cell_size * GRID_SIZE
    grid_origin_y = margin
    header_height = 0
    if header:
        header_height = int(cell_size * 0.55)
        serial_strip_height = int(cell_size * 0.22)
        grid_origin_y = margin + header_height + serial_strip_height

    canvas = np.full((grid_origin_y + size + margin, size + margin * 2, 3), 255, dtype=np.uint8)
    origin_x = margin
    font = cv2.FONT_HERSHEY_SIMPLEX

    if header:
        cv2.rectangle(canvas, (origin_x, margin), (origin_x + size, margin + header_height), header_color, -1)
        letter_w = size / GRID_SIZE
        for i, ch in enumerate(COLUMNS):
            cx = origin_x + int(letter_w * i + letter_w / 2)
            cy = margin + header_height // 2
            scale = 1.1 * (cell_size / 100)
            (tw, th), _ = cv2.getTextSize(ch, font, scale, 3)
            cv2.putText(canvas, ch, (cx - tw // 2, cy + th // 2), font, scale, (255, 255, 255), 3, cv2.LINE_AA)
        serial_text = serial or str((rng or random).randint(100000, 999999))
        (tw, th), _ = cv2.getTextSize(serial_text, font, 0.4, 1)
        serial_y = margin + header_height + serial_strip_height - 6
        cv2.putText(
            canvas, serial_text, (origin_x + size - tw - 6, serial_y), font, 0.4, (30, 30, 200), 1, cv2.LINE_AA
        )

    for i in range(GRID_SIZE + 1):
        y = grid_origin_y + i * cell_size
        cv2.line(canvas, (origin_x, y), (origin_x + size, y), (0, 0, 0), line_thickness)
        x = origin_x + i * cell_size
        cv2.line(canvas, (x, grid_origin_y), (x, grid_origin_y + size), (0, 0, 0), line_thickness)

    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            value = grid[r][c]
            cx = origin_x + c * cell_size + cell_size // 2
            cy = grid_origin_y + r * cell_size + cell_size // 2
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


_HEADER_COLORS = [(200, 130, 40), (90, 160, 60), (60, 90, 190), (150, 90, 190)]  # BGR


def generate_deck(
    num_boards: int,
    boards_per_frame: int = 1,
    seed: int | None = None,
    cell_size: int = 100,
    header: bool = False,
) -> SyntheticDeck:
    rng = random.Random(seed)
    grids = [random_card_grid(rng) for _ in range(num_boards)]
    card_images = [
        render_card(
            g,
            cell_size=cell_size,
            header=header,
            header_color=_HEADER_COLORS[i % len(_HEADER_COLORS)],
            rng=rng,
        )
        for i, g in enumerate(grids)
    ]
    frames = [
        compose_frame(card_images[i : i + boards_per_frame])
        for i in range(0, num_boards, boards_per_frame)
    ]
    return SyntheticDeck(frames=frames, grids=grids)
