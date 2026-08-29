from bingo_solver.bingo import patterns
from bingo_solver.boards.board import Board


def make_grid():
    return [
        [1, 16, 31, 46, 61],
        [2, 17, 32, 47, 62],
        [3, 18, None, 48, 63],
        [4, 19, 34, 49, 64],
        [5, 20, 35, 50, 65],
    ]


def board_with_marks(cells):
    board = Board(board_id="A", grid=make_grid())
    board.marked |= set(cells)
    return board


def test_row_pattern_satisfied_only_when_full_row_marked():
    mask = patterns.ALL_PATTERNS["row-1"]
    board = board_with_marks([(0, 0), (0, 1), (0, 2), (0, 3)])
    assert not patterns.pattern_satisfied(board, mask)
    board.marked.add((0, 4))
    assert patterns.pattern_satisfied(board, mask)


def test_column_pattern():
    mask = patterns.ALL_PATTERNS["col-B"]
    board = board_with_marks([(r, 0) for r in range(5)])
    assert patterns.pattern_satisfied(board, mask)


def test_diagonal_pattern_uses_free_space():
    mask = patterns.ALL_PATTERNS["diagonal-tl-br"]
    # free space at (2,2) is auto-marked; only need the other 4 diagonal cells
    board = board_with_marks([(0, 0), (1, 1), (3, 3), (4, 4)])
    assert patterns.pattern_satisfied(board, mask)


def test_four_corners():
    mask = patterns.ALL_PATTERNS["four-corners"]
    board = board_with_marks([(0, 0), (0, 4), (4, 0)])
    assert not patterns.pattern_satisfied(board, mask)
    board.marked.add((4, 4))
    assert patterns.pattern_satisfied(board, mask)


def test_blackout_requires_every_cell():
    mask = patterns.ALL_PATTERNS["blackout"]
    all_but_one = [(r, c) for r in range(5) for c in range(5) if (r, c) != (0, 0)]
    board = board_with_marks(all_but_one)
    assert not patterns.pattern_satisfied(board, mask)
    board.marked.add((0, 0))
    assert patterns.pattern_satisfied(board, mask)


def test_pattern_groups_cover_expected_names():
    assert len(patterns.PATTERN_GROUPS["any-line"]) == 5 + 5 + 2  # rows + cols + diagonals
    assert patterns.PATTERN_GROUPS["blackout"] == ["blackout"]
    assert patterns.PATTERN_GROUPS["four-corners"] == ["four-corners"]
