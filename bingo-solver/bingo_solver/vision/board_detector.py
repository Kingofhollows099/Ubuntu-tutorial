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


@dataclass
class DetectedRegion:
    image: np.ndarray  # warped, top-down, square BGR image of one card's grid
    corners: np.ndarray  # the 4 source-frame corners that were warped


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
            regions.append(DetectedRegion(image=warped, corners=ordered))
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
        size = self.output_size
        dst = np.array(
            [[0, 0], [size - 1, 0], [size - 1, size - 1], [0, size - 1]],
            dtype=np.float32,
        )
        matrix = cv2.getPerspectiveTransform(ordered_corners, dst)
        return cv2.warpPerspective(frame, matrix, (size, size))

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
