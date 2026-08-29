"""Assigns spreadsheet-style letter IDs (A, B, ... Z, AA, AB, ...) to boards.

26 single letters plus 676 two-letter combinations comfortably covers the
"at least 50 cards" requirement (and far beyond), while staying easy to read
and to shout across a room ("Board AC has one to go!").
"""
from __future__ import annotations

import bisect


class IdAllocator:
    def __init__(self) -> None:
        self._next_index = 0
        self._released: list[int] = []  # sorted indices available for reuse

    def allocate(self) -> str:
        if self._released:
            index = self._released.pop(0)
        else:
            index = self._next_index
            self._next_index += 1
        return self._index_to_letters(index)

    def release(self, letter_id: str) -> None:
        index = self._letters_to_index(letter_id)
        bisect.insort(self._released, index)

    def peek_next(self) -> str:
        index = self._released[0] if self._released else self._next_index
        return self._index_to_letters(index)

    @staticmethod
    def _index_to_letters(index: int) -> str:
        letters = []
        index += 1
        while index > 0:
            index, rem = divmod(index - 1, 26)
            letters.append(chr(ord("A") + rem))
        return "".join(reversed(letters))

    @staticmethod
    def _letters_to_index(letters: str) -> int:
        index = 0
        for ch in letters.upper():
            if not ("A" <= ch <= "Z"):
                raise ValueError(f"Invalid board id '{letters}'")
            index = index * 26 + (ord(ch) - ord("A") + 1)
        return index - 1
