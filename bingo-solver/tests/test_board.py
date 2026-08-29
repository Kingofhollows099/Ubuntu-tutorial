import pytest

from bingo_solver.boards.board import (
    Board,
    FREE_CELL,
    letter_for_number,
    parse_call,
)


def make_grid():
    # B column 1-15, I 16-30, N 31-45 (free at row2), G 46-60, O 61-75
    return [
        [1, 16, 31, 46, 61],
        [2, 17, 32, 47, 62],
        [3, 18, None, 48, 63],
        [4, 19, 34, 49, 64],
        [5, 20, 35, 50, 65],
    ]


def test_free_cell_starts_marked():
    board = Board(board_id="A", grid=make_grid())
    assert board.is_marked(*FREE_CELL)


def test_mark_number_marks_correct_cell_once():
    board = Board(board_id="A", grid=make_grid())
    assert board.mark_number(17) is True
    assert board.is_marked(1, 1)
    assert board.mark_number(17) is False  # already marked


def test_mark_number_not_on_card_is_noop():
    board = Board(board_id="A", grid=make_grid())
    assert board.mark_number(75) is False
    assert board.marked_count() == 1  # only the free cell


def test_letter_for_number():
    assert letter_for_number(1) == "B"
    assert letter_for_number(15) == "B"
    assert letter_for_number(16) == "I"
    assert letter_for_number(45) == "N"
    assert letter_for_number(46) == "G"
    assert letter_for_number(75) == "O"
    with pytest.raises(ValueError):
        letter_for_number(0)
    with pytest.raises(ValueError):
        letter_for_number(76)


@pytest.mark.parametrize(
    "text,expected",
    [("B7", 7), ("b-7", 7), ("N 33", 33), ("O61", 61), ("i16", 16)],
)
def test_parse_call_valid(text, expected):
    assert parse_call(text) == expected


@pytest.mark.parametrize("text", ["", "Z7", "B99", "B", "7"])
def test_parse_call_invalid(text):
    with pytest.raises(ValueError):
        parse_call(text)


def test_fingerprint_excludes_free_space():
    grid = make_grid()
    fp = Board.fingerprint_for(grid)
    assert len(fp) == 24
    assert all(n is not None for n in fp)
