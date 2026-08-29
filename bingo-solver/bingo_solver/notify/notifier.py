"""Alerts the user when a tracked board wins."""
from __future__ import annotations

PATTERN_LABELS = {
    "four-corners": "Four Corners",
    "blackout": "Blackout",
    "letter-x": "Letter X",
    "postage-stamp": "Postage Stamp",
}


def label_for_pattern(pattern_name: str) -> str:
    if pattern_name in PATTERN_LABELS:
        return PATTERN_LABELS[pattern_name]
    if pattern_name.startswith("row-"):
        return f"Row {pattern_name.split('-')[1]}"
    if pattern_name.startswith("col-"):
        return f"Column {pattern_name.split('-')[1]}"
    if pattern_name.startswith("diagonal"):
        return "Diagonal"
    return pattern_name


class Notifier:
    def __init__(self, use_bell: bool = True, use_desktop: bool = True):
        self.use_bell = use_bell
        self.use_desktop = use_desktop

    def bingo(self, board_id: str, pattern_name: str) -> None:
        label = label_for_pattern(pattern_name)
        message = f"BINGO!  Board {board_id} completed {label}"
        banner = "=" * max(50, len(message) + 4)
        bell = "\a" if self.use_bell else ""
        print(f"\n{bell}{banner}\n  {message}\n{banner}\n")
        if self.use_desktop:
            self._desktop_notify(message)

    def _desktop_notify(self, message: str) -> None:
        try:
            import plyer

            plyer.notification.notify(title="Bingo Solver", message=message, timeout=10)
        except Exception:
            pass  # Desktop notifications are a nice-to-have; console + bell always fire.
