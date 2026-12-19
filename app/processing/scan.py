import math

from PIL import Image

Point = tuple[float, float]


def validate(points: list[Point]) -> None:
    if len(points) != 4 or not all(0 <= v <= 1 for p in points for v in p):
        raise ValueError("Coordinates outside image")
    for i, a in enumerate(points):
        b, c = points[(i + 1) % 4], points[(i + 2) % 4]
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if cross < 0.001:
            raise ValueError("Crossed or degenerate corners")


def detect(image: Image.Image) -> tuple[list[Point], float]:
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    proxy = image.convert("L")
    proxy.thumbnail((1000, 1000))
    edges = cv2.Canny(cv2.GaussianBlur(np.asarray(proxy), (5, 5), 0), 40, 135)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
        approx = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        ratio = cv2.contourArea(approx) / (proxy.width * proxy.height)
        if len(approx) != 4 or ratio < 0.15 or not cv2.isContourConvex(approx):
            continue
        coords = [
            (float(x) / (proxy.width - 1), float(y) / (proxy.height - 1))
            for x, y in approx[:, 0, :]
        ]
        start = min(range(4), key=lambda i: sum(coords[i]))
        coords = coords[start:] + coords[:start]
        if coords[1][0] < coords[-1][0]:
            coords = [coords[0], *reversed(coords[1:])]
        validate(coords)
        return coords, round(ratio, 3)
    raise ValueError("No reliable boundary")


def warp(image: Image.Image, points: list[Point]) -> Image.Image:
    import cv2
    import numpy as np

    validate(points)
    cv2.setNumThreads(1)
    source = [(x * (image.width - 1), y * (image.height - 1)) for x, y in points]

    def edge(i: int) -> float:
        return math.dist(source[i], source[(i + 1) % 4])

    width, height = round(max(edge(0), edge(2))) + 1, round(max(edge(1), edge(3))) + 1
    if width * height > 24_000_000 or min(width, height) < 2:
        raise ValueError
    target = [(0, 0), (width - 1, 0), (width - 1, height - 1), (0, height - 1)]
    matrix = cv2.getPerspectiveTransform(
        np.array(source, dtype=np.float32), np.array(target, dtype=np.float32)
    )
    return Image.fromarray(cv2.warpPerspective(np.asarray(image), matrix, (width, height)))


def enhance(image: Image.Image, mode: str) -> Image.Image:
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    gray = np.asarray(image.convert("L"))
    blurred = cv2.medianBlur(gray, 3)
    if mode == "mono":
        result = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
        )
    else:
        result = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8)).apply(blurred)
    return Image.fromarray(result)
