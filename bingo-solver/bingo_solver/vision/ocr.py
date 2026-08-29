"""OCR of a single bingo cell image into an integer, via Tesseract."""
from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

try:
    import pytesseract
except ImportError:  # pragma: no cover - exercised only when dependency missing
    pytesseract = None

_TESSERACT_CONFIG = "--psm 7 -c tessedit_char_whitelist=0123456789"


def read_cell_number(cell_image: np.ndarray) -> Optional[int]:
    """OCR a cropped cell image and return the integer it contains, or None."""
    if pytesseract is None:
        raise RuntimeError(
            "pytesseract is not installed. Install it (and the tesseract-ocr "
            "system package) or supply a custom ocr_fn to GridReader."
        )
    gray = cv2.cvtColor(cell_image, cv2.COLOR_BGR2GRAY) if cell_image.ndim == 3 else cell_image
    h, w = gray.shape[:2]
    # Crop in from the edges so grid lines/borders don't get mistaken for digits.
    margin_h, margin_w = int(h * 0.14), int(w * 0.14)
    if h - 2 * margin_h > 0 and w - 2 * margin_w > 0:
        gray = gray[margin_h : h - margin_h, margin_w : w - margin_w]
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # Upscale small crops; Tesseract is more reliable above ~30px tall glyphs.
    if thresh.shape[0] < 80:
        scale = 80 / thresh.shape[0]
        thresh = cv2.resize(thresh, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    text = pytesseract.image_to_string(thresh, config=_TESSERACT_CONFIG)
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None
