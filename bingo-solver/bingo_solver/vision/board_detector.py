"""Finds bingo-card grids in a camera frame and rectifies each to a square.

Works on a single frame that may contain several physical cards laid out in
view at once (e.g. a phone/webcam pointed at a table) — every roughly
rectangular, sufficiently large quadrilateral is treated as a candidate
card and perspective-warped to a canonical top-down square so the grid
reader can slice it into cells regardless of the camera's viewing angle.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from . import grid_lines


@dataclass
class DetectedRegion:
    image: np.ndarray  # warped, top-down, square BGR image of just the 5x5 number grid
    corners: np.ndarray  # the 4 source-frame corners of the whole card that were warped


class BoardDetector:
    def __init__(
        self,
        min_area_ratio: float = 0.01,
        max_area_ratio: float = 0.95,
        output_size: int = 500,
        approx_epsilon: float = 0.02,
    ):
        self.min_area_ratio = min_area_ratio
        self.max_area_ratio = max_area_ratio
        self.output_size = output_size
        self.approx_epsilon = approx_epsilon

    def detect(self, frame: np.ndarray) -> list[DetectedRegion]:
        if frame is None or frame.size == 0:
            return []
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)
        edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=2)
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

        frame_area = frame.shape[0] * frame.shape[1]
        candidates: list[tuple[float, np.ndarray]] = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < frame_area * self.min_area_ratio or area > frame_area * self.max_area_ratio:
                continue
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, self.approx_epsilon * peri, True)
            if len(approx) != 4 or not cv2.isContourConvex(approx):
                continue
            candidates.append((area, approx.reshape(4, 2).astype(np.float32)))

        candidates = self._drop_nested(candidates)

        regions = []
        for _, corners in candidates:
            ordered = self._order_corners(corners)
            warped = self._warp(frame, ordered)
            # The detected quad is the whole card, which on real bingo cards
            # includes a header band (title + serial number) above the 5x5
            # number grid. Locate the grid's own printed lines and crop to
            # just that — this also cleanly no-ops for a header-less card.
            grid_image = grid_lines.extract_grid(warped, output_size=self.output_size)
            regions.append(DetectedRegion(image=grid_image, corners=ordered))
        return regions

    def _drop_nested(self, candidates):
        """Discard smaller quadrilaterals that sit almost entirely inside a
        larger one — e.g. the 25 individual cell borders that Canny/contour
        detection also happily reports as valid 4-point shapes. We want the
        single largest quad at each location, which is the card/grid's own
        outer boundary (real bingo cards print their grid with little to no
        surrounding margin, so this also lines up closely with the numbers
        grid itself)."""
        candidates = sorted(candidates, key=lambda c: c[0], reverse=True)
        kept: list[tuple[float, np.ndarray]] = []
        for area, corners in candidates:
            center = corners.mean(axis=0)
            if any(cv2.pointPolygonTest(k_corners, tuple(center), False) >= 0 for _, k_corners in kept):
                continue
            kept.append((area, corners))
        return kept

    def _warp(self, frame: np.ndarray, ordered_corners: np.ndarray) -> np.ndarray:
        """Perspective-warp the card to a flat top-down rectangle, preserving
        its true aspect ratio (a card with a header band above the grid is
        taller than it is wide — forcing it square would distort the grid)."""
        top_left, top_right, bottom_right, bottom_left = ordered_corners
        measured_width = max(
            np.linalg.norm(top_right - top_left), np.linalg.norm(bottom_right - bottom_left)
        )
        measured_height = max(
            np.linalg.norm(bottom_left - top_left), np.linalg.norm(bottom_right - top_right)
        )
        out_w = self.output_size
        out_h = int(round(out_w * measured_height / measured_width)) if measured_width > 0 else out_w
        out_h = max(out_h, 1)
        dst = np.array(
            [[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]],
            dtype=np.float32,
        )
        matrix = cv2.getPerspectiveTransform(ordered_corners, dst)
        return cv2.warpPerspective(frame, matrix, (out_w, out_h))

    @staticmethod
    def _order_corners(pts: np.ndarray) -> np.ndarray:
        """Order 4 points as top-left, top-right, bottom-right, bottom-left."""
        s = pts.sum(axis=1)
        diff = np.diff(pts, axis=1).flatten()
        top_left = pts[np.argmin(s)]
        bottom_right = pts[np.argmax(s)]
        top_right = pts[np.argmin(diff)]
        bottom_left = pts[np.argmax(diff)]
        return np.array([top_left, top_right, bottom_right, bottom_left], dtype=np.float32)
