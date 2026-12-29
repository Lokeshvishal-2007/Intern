"""Prepare rendered pages and retain an inverse deskew transform for box mapping."""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class PreparedPage:
    image: np.ndarray
    # Maps prepared-image coordinates back into the original rendered image.
    inverse_deskew: np.ndarray


def preprocess(image: np.ndarray) -> PreparedPage:
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY) if image.ndim == 3 else image
    gray = cv2.fastNlMeansDenoising(gray, None, 8, 7, 21)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    height, width = binary.shape
    identity = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float32)
    coords = np.column_stack(np.where(binary < 128))
    if len(coords) < 100:
        return PreparedPage(binary, identity)

    angle = cv2.minAreaRect(coords)[-1]
    angle = -(90 + angle) if angle < -45 else -angle
    if not 0.3 < abs(angle) < 12:
        return PreparedPage(binary, identity)

    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    deskewed = cv2.warpAffine(
        binary, matrix, (width, height), flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return PreparedPage(deskewed, cv2.invertAffineTransform(matrix))
