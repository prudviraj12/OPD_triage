"""Document image preprocessing with OpenCV (all in memory).

Steps: decode (EXIF orientation applied) → greyscale → resize to an OCR-friendly width →
blur measurement → 90° orientation correction (Tesseract OSD) → noise reduction →
contrast enhancement (CLAHE) → deskew → adaptive binarisation.
"""
from dataclasses import dataclass, field

import numpy as np

MAX_PIXELS = 40_000_000
TARGET_WIDTH = (1600, 3200)
BLUR_THRESHOLD = 80.0  # variance of Laplacian on the resized greyscale image


class ImageError(ValueError):
    pass


@dataclass(slots=True)
class Prepared:
    image: np.ndarray  # binarised, ready for OCR
    gray: np.ndarray
    rotation: int = 0
    deskew_angle: float = 0.0
    blur_score: float = 0.0
    steps: list[str] = field(default_factory=list)


def decode(data: bytes) -> np.ndarray:
    import cv2
    array = np.frombuffer(data, dtype=np.uint8)
    header = cv2.imdecode(array, cv2.IMREAD_REDUCED_GRAYSCALE_8)
    if header is None:
        raise ImageError("The image could not be read. Upload a JPG, PNG or PDF.")
    if header.shape[0] * header.shape[1] * 64 > MAX_PIXELS:
        raise ImageError("The image resolution is too large. Use a photo under 40 megapixels.")
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)  # applies EXIF orientation
    if image is None:
        raise ImageError("The image could not be read. Upload a JPG, PNG or PDF.")
    return image


def to_gray(image: np.ndarray) -> np.ndarray:
    import cv2
    return image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def resize(gray: np.ndarray) -> np.ndarray:
    import cv2
    height, width = gray.shape
    low, high = TARGET_WIDTH
    if width < low:
        scale = low / width
        return cv2.resize(gray, (low, int(height * scale)), interpolation=cv2.INTER_CUBIC)
    if width > high:
        scale = high / width
        return cv2.resize(gray, (high, int(height * scale)), interpolation=cv2.INTER_AREA)
    return gray


def blur_score(gray: np.ndarray) -> float:
    import cv2
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def orientation(gray: np.ndarray, osd) -> int:
    """Degrees to rotate clockwise according to Tesseract OSD (0 when unsure or unavailable)."""
    if osd is None:
        return 0
    try:
        result = osd(gray)
    except Exception:
        return 0
    if result.get("orientation_conf", 0) < 2.0:
        return 0
    return int(result.get("rotate", 0)) % 360


def rotate90(gray: np.ndarray, degrees: int) -> np.ndarray:
    import cv2
    return {90: lambda g: cv2.rotate(g, cv2.ROTATE_90_CLOCKWISE), 180: lambda g: cv2.rotate(g, cv2.ROTATE_180),
            270: lambda g: cv2.rotate(g, cv2.ROTATE_90_COUNTERCLOCKWISE)}.get(degrees, lambda g: g)(gray)


def skew_angle(gray: np.ndarray) -> float:
    """Estimate small skew from the minimum-area rectangle around dark (text) pixels."""
    import cv2
    _, inverted = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    inverted = cv2.dilate(inverted, np.ones((3, 15), np.uint8))  # merge characters into text lines
    lines, _ = cv2.findContours(inverted, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    angles, weights = [], []
    for contour in lines:
        (_, _), (w, h), angle = cv2.minAreaRect(contour)
        if w < h:
            w, h = h, w
            angle -= 90
        if w > 120 and w > 4 * h:  # long thin shapes = text lines
            angles.append(((angle + 45) % 90) - 45)
            weights.append(w)
    if not angles:
        return 0.0
    return float(np.average(angles, weights=weights))


def deskew(gray: np.ndarray, angle: float) -> np.ndarray:
    import cv2
    height, width = gray.shape
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    return cv2.warpAffine(gray, matrix, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def prepare(image: np.ndarray, osd=None) -> Prepared:
    import cv2
    steps = []
    gray = resize(to_gray(image))
    steps.append(f"greyscale and resized to {gray.shape[1]}×{gray.shape[0]}")
    score = blur_score(gray)
    rotation = orientation(gray, osd)
    if rotation:
        gray = rotate90(gray, rotation)
        steps.append(f"rotated {rotation}°")
    gray = cv2.medianBlur(gray, 3)
    steps.append("noise reduction (median 3×3)")
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    steps.append("contrast enhancement (CLAHE)")
    angle = skew_angle(gray)
    if 0.3 <= abs(angle) <= 15:
        gray = deskew(gray, angle)
        steps.append(f"deskewed {angle:+.1f}°")
    else:
        angle = 0.0
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    steps.append("adaptive binarisation")
    return Prepared(binary, gray, rotation, round(angle, 2), round(score, 1), steps)
