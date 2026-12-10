"""Gazette page layout analysis, column segmentation, and HTML comparison (Feature F1.3)."""

from __future__ import annotations

import base64
import html
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np


def _require_cv2() -> Any:
    """Import cv2 on demand or raise OcrUnavailable with install guidance."""
    try:
        import cv2
    except ImportError as exc:
        from app.f1_collect.ocr import OcrUnavailable

        raise OcrUnavailable(
            "OpenCV is required for layout detection; install opencv-python-headless."
        ) from exc
    return cv2


# @feature F1.3  PageLayout - structural layout descriptor for multi-column legal gazettes
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
@dataclass(frozen=True)
class PageLayout:
    """Bounding coordinates and partition ratios for a two-column legal gazette page.

    Inputs:
        method: Layout detection strategy ('vertical_rule', 'gap', or 'none').
        split_x_ratio: Horizontal ratio (0..1) dividing left and right columns.
        body_top_ratio: Vertical ratio (0..1) below the running header line.
        body_bottom_ratio: Vertical ratio (0..1) above the footer line.

    Outputs:
        Immutable PageLayout instance.

    Example:
        >>> layout = PageLayout("vertical_rule", 0.5, 0.08, 0.95)
        >>> layout.method
        'vertical_rule'
    """

    method: str
    split_x_ratio: float | None
    body_top_ratio: float | None
    body_bottom_ratio: float | None


# @feature F1.3  detect_layout - detects horizontal header line and vertical column divider
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def detect_layout(gray: np.ndarray) -> PageLayout:
    """Analyze grayscale page to locate running header line and central column divider.

    Inputs:
        gray: Grayscale page image as 2D uint8 numpy array.

    Outputs:
        PageLayout containing detected split ratios or fallback 'none'.

    Example:
        >>> arr = np.ones((100, 100), dtype=np.uint8) * 255
        >>> layout = detect_layout(arr)
        >>> layout.method in ("none", "gap", "vertical_rule")
        True
    """
    if gray.ndim != 2:
        raise ValueError(f"Expected 2D grayscale image array, got shape {gray.shape}")
    h, w = gray.shape[:2]
    if h < 20 or w < 20:
        return PageLayout("none", None, None, None)

    cv2 = _require_cv2()
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(3, h // 300)))
    open_k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(10, int(h * 0.25))))
    vertical = cv2.morphologyEx(
        cv2.morphologyEx(binary, cv2.MORPH_CLOSE, close_k),
        cv2.MORPH_OPEN,
        open_k,
    )

    lo, hi = int(w * 0.30), int(w * 0.70)
    col = (vertical[:, lo:hi] > 0).sum(axis=0).astype(np.float64)

    if col.size and col.max() >= 0.25 * h:
        peak = int(np.argmax(col)) + lo
        near = np.where(col >= 0.5 * col.max())[0] + lo
        near = near[np.abs(near - peak) <= max(6, int(w * 0.01))]
        x0, x1 = int(near.min()), int(near.max())
        rows = np.where((vertical[:, x0 : x1 + 1] > 0).any(axis=1))[0]
        top = max(0, int(rows.min()) - max(2, int(0.003 * h)))
        return PageLayout(
            method="vertical_rule",
            split_x_ratio=float((x0 + x1) // 2) / w,
            body_top_ratio=float(top) / h,
            body_bottom_ratio=float(rows.max()) / h,
        )

    return _detect_layout_gap(binary, vertical, h, w, lo, hi)


def _detect_layout_gap(
    binary: np.ndarray,
    vertical: np.ndarray,
    h: int,
    w: int,
    lo: int,
    hi: int,
) -> PageLayout:
    """Locate whitespace column separation gap when no vertical rule is drawn."""
    cv2 = _require_cv2()
    no_lines = cv2.subtract(binary, vertical)
    band = no_lines[int(h * 0.2) : int(h * 0.92), :]
    if band.size == 0:
        return PageLayout("none", None, None, None)

    profile = band.sum(axis=0).astype(np.float64)
    k = max(5, w // 200)
    profile = np.convolve(profile, np.ones(k) / k, mode="same")
    sub_profile = profile[lo:hi]
    if sub_profile.size == 0 or sub_profile.max() == 0:
        return PageLayout("none", None, None, None)

    empty = sub_profile <= 0.05 * sub_profile.max()
    best_len, best_start, cur_len, cur_start = 0, 0, 0, 0
    for i, e in enumerate(empty):
        if e:
            if cur_len == 0:
                cur_start = i
            cur_len += 1
            if cur_len > best_len:
                best_len, best_start = cur_len, cur_start
        else:
            cur_len = 0

    if best_len >= w * 0.015:
        return PageLayout(
            method="gap",
            split_x_ratio=float(lo + best_start + best_len // 2) / w,
            body_top_ratio=None,
            body_bottom_ratio=None,
        )
    return PageLayout("none", None, None, None)


# @feature F1.3  split_regions - slices page image into ordered reading regions
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def split_regions(
    img: np.ndarray,
    layout: PageLayout,
    *,
    lang: str = "fra",
) -> list[tuple[str, np.ndarray]]:
    """Slice page into header, left, and right regions according to language reading order.

    Inputs:
        img: Grayscale or binary image array.
        layout: PageLayout with split ratios.
        lang: Language code ('ara' reads header->right->left, others read header->left->right).

    Outputs:
        Ordered list of (region_name, image_slice) tuples.

    Example:
        >>> arr = np.zeros((200, 200), dtype=np.uint8)
        >>> regions = split_regions(arr, PageLayout("none", None, None, None))
        >>> regions[0][0]
        'full'
    """
    if layout.split_x_ratio is None:
        return [("full", img)]

    h, w = img.shape[:2]
    x = int(layout.split_x_ratio * w)
    margin = max(4, int(0.004 * w))
    top = int((layout.body_top_ratio or 0) * h)

    result: list[tuple[str, np.ndarray]] = []
    if top > 0.05 * h:
        result.append(("header", img[:top, :]))
    else:
        top = 0

    left_slice = img[top:, : max(1, x - margin)]
    right_slice = img[top:, min(w, x + margin) :]

    if lang.startswith("ar"):
        result.append(("right", right_slice))
        result.append(("left", left_slice))
    else:
        result.append(("left", left_slice))
        result.append(("right", right_slice))

    return result


# @feature F1.3  save_layout_debug - renders layout split overlay for visual diagnostics
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def save_layout_debug(path: Path, gray: np.ndarray, layout: PageLayout) -> None:
    """Save diagnostic thumbnail illustrating detected column and header partitions.

    Inputs:
        path: Output image destination path.
        gray: Grayscale page array.
        layout: PageLayout containing partition ratios.

    Outputs:
        None; writes JPEG/PNG thumbnail image to disk.

    Example:
        >>> arr = np.zeros((100, 100), dtype=np.uint8)
        >>> save_layout_debug(Path("thumb.jpg"), arr, PageLayout("none", None, None, None))
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2 = _require_cv2()
    dbg = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    h, w = gray.shape[:2]
    if layout.split_x_ratio is not None:
        x = int(layout.split_x_ratio * w)
        cv2.line(dbg, (x, 0), (x, h), (0, 0, 255), 3)
        if layout.body_top_ratio:
            y = int(layout.body_top_ratio * h)
            cv2.line(dbg, (0, y), (w, y), (255, 0, 0), 3)
    resized = cv2.resize(dbg, None, fx=0.4, fy=0.4, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(path), resized)


# @feature F1.3  build_compare_html - builds side-by-side interactive OCR review document
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def build_compare_html(
    img_gray: np.ndarray,
    page_num: int,
    regions_text: Sequence[tuple[str, Sequence[str]]],
    out_path: Path,
    *,
    lang: str = "fra",
) -> Path:
    """Generate self-contained HTML page comparing original scanned image against extracted text.

    Inputs:
        img_gray: Grayscale page image.
        page_num: 1-based page index.
        regions_text: Sequence of (region_name, lines) tuples.
        out_path: Output HTML destination.
        lang: Language ('ara' sets RTL, others set LTR).

    Outputs:
        Resolved output Path of generated HTML file.

    Example:
        >>> arr = np.zeros((50, 50), np.uint8)
        >>> p = build_compare_html(arr, 1, [("full", ["Text"])], Path("test.html"))
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2 = _require_cv2()
    success, encoded = cv2.imencode(".png", img_gray)
    b64_img = base64.b64encode(encoded).decode("ascii") if success else ""
    direction = "rtl" if lang.startswith("ar") else "ltr"

    blocks_html: list[str] = []
    for reg_name, lines in regions_text:
        escaped_lines = "<br>\n".join(html.escape(line) for line in lines)
        blocks_html.append(
            f'<div class="region-block">\n'
            f"  <h3>Region: {html.escape(reg_name)}</h3>\n"
            f'  <div class="region-content">{escaped_lines}</div>\n'
            f"</div>"
        )
    rendered_blocks = "\n".join(blocks_html)

    doc = f"""<!DOCTYPE html>
<html dir="{direction}">
<head>
  <meta charset="utf-8">
  <title>OCR Review - Page {page_num:03d}</title>
  <style>
    body {{ font-family: sans-serif; margin: 20px; display: flex; gap: 20px; }}
    .image-panel {{ flex: 1; text-align: center; }}
    .image-panel img {{ max-width: 100%; border: 1px solid #ccc; }}
    .text-panel {{ flex: 1; overflow-y: auto; max-height: 90vh; }}
    .region-block {{ margin-bottom: 20px; border-bottom: 1px solid #ddd; padding-bottom: 10px; }}
    .region-content {{ font-family: monospace; white-space: pre-wrap; }}
  </style>
</head>
<body>
  <div class="image-panel">
    <h2>Page {page_num:03d} Original Scan</h2>
    <img src="data:image/png;base64,{b64_img}" alt="Scan">
  </div>
  <div class="text-panel">
    <h2>Extracted Text</h2>
    {rendered_blocks}
  </div>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")
    return out_path
