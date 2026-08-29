import random

from bingo_solver import synthetic
from bingo_solver.vision import grid_lines


def test_finds_grid_bounds_excluding_header():
    grid = synthetic.random_card_grid(random.Random(1))
    card = synthetic.render_card(grid, cell_size=100, header=True)
    bounds = grid_lines.find_grid_bounds(card)
    assert bounds is not None
    top, bottom, left, right = bounds
    # The header band sits above the grid, so the found top edge should be
    # well below the very top of the image (not row 0).
    assert top > card.shape[0] * 0.1
    # The grid itself should be roughly square (5x5 cells of equal size).
    height = bottom - top
    width = right - left
    assert abs(height - width) < 0.15 * max(height, width)


def test_no_header_card_falls_back_to_full_image_bounds():
    grid = synthetic.random_card_grid(random.Random(2))
    card = synthetic.render_card(grid, cell_size=100, header=False)
    bounds = grid_lines.find_grid_bounds(card)
    assert bounds is not None
    top, bottom, left, right = bounds
    # With no header, the grid lines span nearly the entire (small-margin) image.
    assert top < card.shape[0] * 0.05
    assert bottom > card.shape[0] * 0.9


def test_extract_grid_returns_requested_square_size():
    grid = synthetic.random_card_grid(random.Random(3))
    card = synthetic.render_card(grid, cell_size=100, header=True)
    out = grid_lines.extract_grid(card, output_size=333)
    assert out.shape[:2] == (333, 333)
