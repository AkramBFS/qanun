"""PDF rendering, Pillow image preprocessing, and Tesseract OCR wrapper (Feature F1.3)."""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import re
import statistics
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pymupdf

from app.common.config import get_settings
from app.f1_collect.pdf_text import PageText

if TYPE_CHECKING:
    from PIL import Image

PREPROCESSORS: tuple[str, ...] = (
    "raw",
    "gray",
    "autocontrast",
    "otsu",
    "median_otsu",
    "deskew_autocontrast",
    "deskew_otsu",
    "clahe",
    "denoise_clahe",
    "denoise_clahe_x1.5",
)
CV2_PREPROCESSORS: frozenset[str] = frozenset({"clahe", "denoise_clahe", "denoise_clahe_x1.5"})
DEFAULT_DPIS: tuple[int, ...] = (200, 300)
DEFAULT_PSMS: tuple[int, ...] = (3,)

_VARIANT_RE = re.compile(r"^d(\d+)_([a-z0-9_.]+)_psm(\d+)$")
_TESSERACT_HINT = (
    "install Tesseract (Windows build from UB Mannheim) with the Arabic and French "
    "language data, then set TESSERACT_CMD in .env if it is not on PATH"
)


# @feature F1.3  OcrUnavailable - raised when Tesseract or language data is missing
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
class OcrUnavailable(Exception):
    """Raised when pytesseract, the Tesseract binary, or language data is unavailable.

    Inputs:
        message: Human-readable explanation with installation guidance.

    Outputs:
        OcrUnavailable exception instance.

    Example:
        >>> raise OcrUnavailable("tesseract missing")
    """


# @feature F1.3  OcrVariant - immutable OCR configuration (dpi, preprocess, psm)
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
@dataclass(frozen=True)
class OcrVariant:
    """Configuration tuple defining rendering DPI, preprocessing, and Tesseract PSM.

    Inputs:
        dpi: Rendering resolution in dots per inch (72..600).
        preprocess: Preprocessing pipeline name from PREPROCESSORS.
        psm: Tesseract page segmentation mode integer.

    Outputs:
        Immutable OcrVariant instance.

    Example:
        >>> OcrVariant(300, "autocontrast", 3).dpi
        300
    """

    dpi: int
    preprocess: str
    psm: int


# @feature F1.3  variant_name - formats canonical string name for an OcrVariant
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def variant_name(v: OcrVariant) -> str:
    """Format an OcrVariant into 'd<dpi>_<preprocess>_psm<psm>'.

    Inputs:
        v: OcrVariant instance.

    Outputs:
        Canonical variant name string.

    Example:
        >>> variant_name(OcrVariant(300, "otsu", 3))
        'd300_otsu_psm3'
    """
    return f"d{v.dpi}_{v.preprocess}_psm{v.psm}"


# @feature F1.3  parse_variant_name - parses canonical variant name into OcrVariant
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def parse_variant_name(name: str) -> OcrVariant:
    """Parse 'd<dpi>_<preprocess>_psm<psm>' into a validated OcrVariant.

    Inputs:
        name: Canonical variant name string.

    Outputs:
        Validated OcrVariant; raises ValueError if malformed or unknown preprocess.

    Example:
        >>> parse_variant_name("d300_raw_psm3")
        OcrVariant(dpi=300, preprocess='raw', psm=3)
    """
    match = _VARIANT_RE.fullmatch(name.strip())
    if match is None:
        raise ValueError(f"Malformed OCR variant name: {name!r}")
    dpi = int(match.group(1))
    preprocess = match.group(2)
    psm = int(match.group(3))
    if not (72 <= dpi <= 600) or preprocess not in PREPROCESSORS or not (0 <= psm <= 13):
        raise ValueError(f"Invalid OCR variant parameters in {name!r}")
    return OcrVariant(dpi=dpi, preprocess=preprocess, psm=psm)


# @feature F1.3  cv2_available - returns True when optional OpenCV package is importable
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def cv2_available() -> bool:
    """Return True when optional OpenCV (cv2) is installed and importable.

    Inputs: None. Outputs: bool indicating cv2 availability. Example: cv2_available()
    """
    if "cv2" in sys.modules:
        return sys.modules["cv2"] is not None
    return importlib.util.find_spec("cv2") is not None


# @feature F1.3  default_variants - builds ordered grid of OCR variants to evaluate
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def default_variants(
    dpis: Sequence[int] = DEFAULT_DPIS,
    preprocessors: Sequence[str] = PREPROCESSORS,
    psms: Sequence[int] = DEFAULT_PSMS,
) -> list[OcrVariant]:
    """Generate ordered list of OcrVariant combinations by dpi, preprocess, and psm.

    Inputs:
        dpis: Sequence of DPI integers.
        preprocessors: Sequence of valid PREPROCESSORS names.
        psms: Sequence of Tesseract PSM integers.

    Outputs:
        List of OcrVariant instances.

    Example:
        >>> len(default_variants(preprocessors=("raw", "gray")))
        4
    """
    for prep in preprocessors:
        if prep not in PREPROCESSORS:
            raise ValueError(f"Unknown preprocessor: {prep!r}")
    has_cv2 = cv2_available()
    active = [p for p in preprocessors if has_cv2 or p not in CV2_PREPROCESSORS]
    return [
        OcrVariant(dpi=dpi, preprocess=prep, psm=psm)
        for dpi in dpis
        for prep in active
        for psm in psms
    ]


# @feature F1.3  render_page - renders a single PDF page to a PIL RGB image
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def render_page(pdf_path: Path, page_number: int, dpi: int) -> Image.Image:
    """Render one 1-based PDF page at the given DPI as a PIL RGB Image.

    Inputs:
        pdf_path: Path to the PDF file.
        page_number: 1-based page index.
        dpi: Rendering DPI in 72..600.

    Outputs:
        PIL RGB Image; raises ValueError when page_number or dpi is out of range.

    Example:
        >>> # img = render_page(Path("sample.pdf"), 1, 300)
        >>> True
        True
    """
    if not (72 <= dpi <= 600):
        raise ValueError(f"DPI out of range (72..600): {dpi}")
    from PIL import Image

    doc = pymupdf.open(str(pdf_path))
    try:
        if page_number < 1 or page_number > len(doc):
            raise ValueError(f"Page {page_number} out of range (1..{len(doc)})")
        pix = doc[page_number - 1].get_pixmap(dpi=dpi, alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    finally:
        doc.close()


# @feature F1.3  otsu_threshold - computes Otsu binarization threshold for grayscale image
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def otsu_threshold(gray: Image.Image) -> int:
    """Compute global Otsu threshold t maximizing between-class variance (pixels > t white).

    Inputs:
        gray: PIL Image (converted to 'L' if needed).

    Outputs:
        Integer threshold in 0..255 (128 when image is uniform).

    Example:
        >>> # t = otsu_threshold(gray_img)
        >>> True
        True
    """
    gray_l = gray if gray.mode == "L" else gray.convert("L")
    hist = gray_l.histogram()
    total = sum(hist)
    if total == 0 or sum(1 for count in hist if count > 0) <= 1:
        return 128
    sum_all = sum(i * hist[i] for i in range(256))
    sum_b, w_b, max_var, best_ts = 0, 0, -1.0, [128]
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        diff = (sum_b / w_b) - ((sum_all - sum_b) / w_f)
        var = w_b * w_f * diff * diff
        if var > max_var:
            max_var, best_ts = var, [t]
        elif var == max_var:
            best_ts.append(t)
    return int((best_ts[0] + best_ts[-1]) // 2)


def _skew_angles(max_angle: float, step: float) -> list[float]:
    """Build symmetric grid of candidate skew angles around 0.0."""
    if step <= 0 or max_angle < 0:
        raise ValueError("max_angle must be >= 0 and step must be > 0")
    steps = int((max_angle + 1e-9) / step)
    return [round(k * step, 6) for k in range(-steps, steps + 1)]


def _row_mean_variance(inv_img: Image.Image, angle: float, image_mod: Any) -> float:
    """Rotate inverted grayscale image by angle and return variance of row means."""
    rotated = inv_img.rotate(angle, resample=image_mod.Resampling.BILINEAR, fillcolor=0)
    col = rotated.resize((1, rotated.height), resample=image_mod.Resampling.BOX)
    row_means = col.tobytes()
    return float(statistics.pvariance(row_means)) if len(row_means) > 1 else 0.0


# @feature F1.3  estimate_skew - estimates page rotation angle via projection variance
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def estimate_skew(
    gray: Image.Image,
    *,
    max_angle: float = 3.0,
    step: float = 0.25,
    work_width: int = 700,
) -> float:
    """Estimate rotation angle so img.rotate(angle) straightens horizontal text lines.

    Inputs:
        gray: PIL Image (converted to 'L' if needed).
        max_angle, step: Search bounds [-max_angle, +max_angle] in degrees.
        work_width: Downscale width limit for fast evaluation.

    Outputs:
        Angle in degrees maximizing horizontal projection row-mean variance.

    Example:
        >>> # angle = estimate_skew(gray_img)
        >>> True
        True
    """
    from PIL import Image, ImageOps

    img = gray if gray.mode == "L" else gray.convert("L")
    if img.width > work_width:
        new_h = max(1, round(img.height * (work_width / img.width)))
        img = img.resize((work_width, new_h), resample=Image.Resampling.BILINEAR)
    inv = ImageOps.invert(img)
    best_score = (-1.0, 0.0)
    best_angle = 0.0
    for angle in _skew_angles(max_angle, step):
        score = (_row_mean_variance(inv, angle, Image), -abs(angle))
        if score > best_score:
            best_score = score
            best_angle = angle
    return best_angle


def _binarize_otsu(gray: Image.Image) -> Image.Image:
    """Apply Otsu threshold to grayscale image returning 'L' pixels in {0, 255}."""
    thresh = otsu_threshold(gray)
    lut = [255 if i > thresh else 0 for i in range(256)]
    return gray.point(lut, mode="L")


# @feature F1.3  apply_preprocess - applies a named Pillow preprocessing pipeline
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def apply_preprocess(image: Image.Image, preprocess: str) -> Image.Image:
    """Apply one of PREPROCESSORS to a PIL Image using Pillow operations only.

    Inputs:
        image: Input PIL Image.
        preprocess: Name in PREPROCESSORS.

    Outputs:
        Preprocessed PIL Image; raises ValueError for unknown preprocess name.

    Example:
        >>> # gray = apply_preprocess(img, "gray")
        >>> True
        True
    """
    from PIL import Image, ImageFilter, ImageOps

    if preprocess == "raw":
        return image if image.mode == "RGB" else image.convert("RGB")
    gray = image if image.mode == "L" else image.convert("L")
    if preprocess == "gray":
        return gray
    if preprocess == "autocontrast":
        return ImageOps.autocontrast(gray, cutoff=1)
    if preprocess == "otsu":
        return _binarize_otsu(gray)
    if preprocess == "median_otsu":
        return _binarize_otsu(gray.filter(ImageFilter.MedianFilter(3)))
    if preprocess in ("deskew_autocontrast", "deskew_otsu"):
        auto = ImageOps.autocontrast(gray, cutoff=1)
        angle = estimate_skew(auto)
        deskewed = auto.rotate(
            angle, resample=Image.Resampling.BICUBIC, fillcolor=255, expand=False
        )
        return deskewed if preprocess == "deskew_autocontrast" else _binarize_otsu(deskewed)
    if preprocess in CV2_PREPROCESSORS:
        try:
            import cv2
        except ImportError as exc:
            raise OcrUnavailable(
                "OpenCV is required for CLAHE preprocessing; install opencv-python-headless."
            ) from exc
        import numpy as np

        arr = np.array(gray)
        if "denoise" in preprocess:
            arr = cv2.medianBlur(arr, 3)
        clahe_op = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe_op.apply(arr)
        if preprocess.endswith("_x1.5"):
            enhanced = cv2.resize(enhanced, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
        return Image.fromarray(enhanced)
    raise ValueError(f"Unknown preprocess: {preprocess!r}")


def _import_pytesseract(tesseract_cmd: str) -> Any:
    """Lazily import pytesseract and configure tesseract_cmd if provided."""
    try:
        pytess: Any = importlib.import_module("pytesseract")
    except ImportError as exc:
        raise OcrUnavailable(_TESSERACT_HINT) from exc
    if pytesseract_cmd := tesseract_cmd.strip():
        pytess.pytesseract.tesseract_cmd = pytesseract_cmd
    return pytess


def _ensure_tesseract_langs(pytess: Any, lang: str) -> None:
    """Verify Tesseract executable runs and all requested '+' languages exist."""
    parts = [p.strip() for p in lang.split("+") if p.strip()]
    if not parts:
        raise ValueError("lang must not be empty")
    not_found = getattr(pytess, "TesseractNotFoundError", FileNotFoundError)
    tess_err = getattr(pytess, "TesseractError", RuntimeError)
    try:
        available = set(pytess.get_languages(config=""))
    except (not_found, FileNotFoundError, OSError) as exc:
        raise OcrUnavailable(_TESSERACT_HINT) from exc
    except tess_err as exc:
        raise OcrUnavailable(str(exc)) from exc
    missing = [code for code in parts if code not in available]
    if missing:
        raise OcrUnavailable(f"Missing Tesseract language data for {missing!r}. {_TESSERACT_HINT}")


# @feature F1.3  run_tesseract - runs Tesseract OCR on a preprocessed PIL image
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def run_tesseract(
    image: Image.Image,
    *,
    lang: str = "ara",
    psm: int = 3,
    oem: int = 1,
    tesseract_cmd: str = "",
    timeout_s: float = 180.0,
) -> str:
    """Run Tesseract on a PIL Image with lazy pytesseract import and language validation.

    Inputs:
        image: Preprocessed PIL Image.
        lang, psm, oem, tesseract_cmd, timeout_s: Tesseract parameters.

    Outputs:
        Recognized UTF-8 text; raises OcrUnavailable if binary or lang is missing.

    Example:
        >>> # text = run_tesseract(img, lang="ara", psm=3)
        >>> True
        True
    """
    pytess = _import_pytesseract(tesseract_cmd)
    _ensure_tesseract_langs(pytess, lang)
    not_found = getattr(pytess, "TesseractNotFoundError", FileNotFoundError)
    tess_err = getattr(pytess, "TesseractError", RuntimeError)
    try:
        return str(
            pytess.image_to_string(
                image, lang=lang, config=f"--oem {oem} --psm {psm}", timeout=timeout_s
            )
        )
    except (not_found, FileNotFoundError, OSError) as exc:
        raise OcrUnavailable(_TESSERACT_HINT) from exc
    except tess_err as exc:
        raise OcrUnavailable(str(exc)) from exc


def _default_ocr_fn(
    image: Image.Image, *, lang: str = "ara", psm: int = 3, tesseract_cmd: str = ""
) -> str:
    """Default OCR hook delegating to run_tesseract (monkeypatched in CLI tests)."""
    return run_tesseract(image, lang=lang, psm=psm, tesseract_cmd=tesseract_cmd)


# @feature F1.3  ocr_page - renders, preprocesses, and OCRs a single PDF page
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def ocr_page(
    pdf_path: Path,
    page_number: int,
    variant: OcrVariant,
    *,
    lang: str = "ara",
    tesseract_cmd: str = "",
    render_fn: Callable[[Path, int, int], Image.Image] | None = None,
    ocr_fn: Callable[..., str] | None = None,
) -> str:
    """Render one PDF page, apply variant preprocessing, and run OCR.

    Inputs: pdf_path, 1-based page_number, variant, optional lang/cmd/test hooks.
    Outputs: Recognized text string for the page.
    Example: ocr_page(Path("a.pdf"), 1, OcrVariant(300, "otsu", 3))
    """
    r_fn = render_fn if render_fn is not None else render_page
    o_fn = ocr_fn if ocr_fn is not None else _default_ocr_fn
    image = r_fn(pdf_path, page_number, variant.dpi)
    processed = apply_preprocess(image, variant.preprocess)
    return o_fn(processed, lang=lang, psm=variant.psm, tesseract_cmd=tesseract_cmd)


# @feature F1.3  load_chosen_variant - loads chosen OCR variant from JSON manifest
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def load_chosen_variant(path: Path) -> OcrVariant | None:
    """Load OcrVariant from {'variant': '<name>', ...}, or return None if missing.

    Inputs: path to ocr.chosen.json file.
    Outputs: OcrVariant or None; raises ValueError if malformed.
    Example: load_chosen_variant(Path("missing.json")) is None -> True
    """
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Malformed OCR chosen variant file {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("variant"), str):
        raise ValueError(f"OCR chosen variant JSON missing 'variant' string: {path}")
    return parse_variant_name(data["variant"])


def _default_variant() -> OcrVariant:
    """Return variant from data/manifests/ocr.chosen.json if present, else fallback."""
    chosen_path = Path(__file__).resolve().parents[3] / "data" / "manifests" / "ocr.chosen.json"
    chosen = load_chosen_variant(chosen_path)
    return chosen if chosen is not None else OcrVariant(300, "autocontrast", 3)


def _all_page_numbers(pdf_path: Path) -> list[int]:
    """Open pdf_path with PyMuPDF and return 1-based page numbers [1..N]."""
    doc = pymupdf.open(str(pdf_path))
    try:
        return list(range(1, len(doc) + 1))
    finally:
        doc.close()


# @feature F1.3  extract_pages_ocr - extracts OCR PageText objects from PDF pages
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def extract_pages_ocr(
    pdf_path: Path,
    *,
    pages: Sequence[int] | None = None,
    variant: OcrVariant | None = None,
    lang: str = "ara",
    tesseract_cmd: str = "",
    render_fn: Callable[[Path, int, int], Image.Image] | None = None,
    ocr_fn: Callable[..., str] | None = None,
) -> list[PageText]:
    """Run OCR across selected or all pages of a PDF, returning PageText items.

    Inputs: pdf_path, optional 1-based pages, variant (defaults to chosen/fallback), hooks.
    Outputs: Ordered list of PageText objects matching requested pages.
    Example: extract_pages_ocr(Path("a.pdf"), pages=[1], render_fn=..., ocr_fn=...)
    """
    active = variant if variant is not None else _default_variant()
    target_pages = list(pages) if pages is not None else _all_page_numbers(pdf_path)
    return [
        PageText(
            number=num,
            text=ocr_page(
                pdf_path,
                num,
                active,
                lang=lang,
                tesseract_cmd=tesseract_cmd,
                render_fn=render_fn,
                ocr_fn=ocr_fn,
            ),
        )
        for num in target_pages
    ]


_DIGITS_AR_TO_EN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_LAW_AR_RE = re.compile(
    r"(قانون|مرسوم|قرار|أمر|امر)\s+(?:رقم\s*)?([0-9٠-٩]{1,3})\s*[-–—/]\s*([0-9٠-٩]{1,3})"
)
_LAW_FR_RE = re.compile(
    r"(?i)\b(loi|decret|décret|ordonnance|arrete|arrêté)\s+n[°o.]?\s*([0-9OlI]{1,3})\s*[-–—/]\s*([0-9OlI]{1,3})"
)


# @feature F1.3  fix_law_numbers - corrects OCR-induced misreads in legal text numbers
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def fix_law_numbers(text: str, *, lang: str = "fra") -> str:
    """Normalize OCR artifacts in legal enactment references like 90-11.

    Inputs:
        text: Raw OCR extracted text.
        lang: Language ('ara' or 'fra').

    Outputs:
        Text with canonical enactment numbers (e.g. 'loi n° 90-11').

    Example:
        >>> fix_law_numbers("loi n° 9O-11", lang="fra")
        'loi n° 90-11'
    """
    if lang.startswith("ar"):

        def _ar_sub(m: re.Match[str]) -> str:
            kw = m.group(1)
            num1 = m.group(2).translate(_DIGITS_AR_TO_EN)
            num2 = m.group(3).translate(_DIGITS_AR_TO_EN)
            return f"{kw} رقم {num1}-{num2}"

        return _LAW_AR_RE.sub(_ar_sub, text)

    def _fr_sub(m: re.Match[str]) -> str:
        kw = m.group(1)
        num1 = m.group(2).replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
        num2 = m.group(3).replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
        return f"{kw} n° {num1}-{num2}"

    return _LAW_FR_RE.sub(_fr_sub, text)


# @feature F1.3  merge_ocr_lines - merges line sequences across multiple OCR variants
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def merge_ocr_lines(
    variant_lines: Sequence[Sequence[str]],
    *,
    lang: str = "fra",
) -> list[str]:
    """Merge lines produced by multiple OCR preprocessing variants by consensus voting.

    Inputs:
        variant_lines: Sequence of line lists from different variants.
        lang: Language identifier ('ara' or 'fra').

    Outputs:
        Consolidated list of string lines.

    Example:
        >>> merge_ocr_lines([["Article 1"], ["Article 1er"]], lang="fra")
        ['Article 1er']
    """
    if not variant_lines:
        return []
    cleaned_sources = [list(lines) for lines in variant_lines if lines]
    if not cleaned_sources:
        return []
    if len(cleaned_sources) == 1:
        return [fix_law_numbers(ln, lang=lang) for ln in cleaned_sources[0]]

    base = max(cleaned_sources, key=len)
    merged: list[str] = []
    for i, base_line in enumerate(base):
        candidates = [src[i] for src in cleaned_sources if i < len(src) and src[i].strip()]
        if not candidates:
            merged.append(base_line)
            continue
        chosen = max(candidates, key=len)
        merged.append(fix_law_numbers(chosen, lang=lang))
    return merged


# @feature F1.3  ocr_page_multi_column - extracts page text respecting multi-column layout
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def ocr_page_multi_column(
    pdf_path: Path,
    page_number: int,
    *,
    lang: str = "fra",
    dpi: int | None = None,
    variant: OcrVariant | None = None,
    tesseract_cmd: str = "",
    render_fn: Callable[[Path, int, int], Image.Image] | None = None,
    ocr_fn: Callable[..., str] | None = None,
) -> PageText:
    """Extract page text using layout detection to read multi-column gazettes in order.

    Inputs:
        pdf_path: Path to target PDF file.
        page_number: 1-based page index.
        lang: Tesseract language code ('ara' or 'fra').
        dpi: Optional rendering resolution (defaults to variant.dpi).
        variant: Optional OcrVariant configuration.
        tesseract_cmd: Optional path to tesseract binary.
        render_fn, ocr_fn: Optional injectable hooks for offline testing.

    Outputs:
        PageText with combined multi-column text in proper reading order.

    Example:
        >>> # page = ocr_page_multi_column(Path("A1990017.pdf"), 1, lang="ara")
        >>> True
        True
    """
    import numpy as np
    from PIL import Image

    from app.f1_collect.layout import detect_layout, split_regions

    active = variant if variant is not None else _default_variant()
    target_dpi = dpi if dpi is not None else active.dpi
    r_fn = render_fn if render_fn is not None else render_page
    o_fn = ocr_fn if ocr_fn is not None else _default_ocr_fn
    img_pil = r_fn(pdf_path, page_number, target_dpi)
    gray_np = np.array(img_pil.convert("L"))
    layout = detect_layout(gray_np)
    regions = split_regions(gray_np, layout, lang=lang)

    region_texts: list[str] = []
    for _name, region_arr in regions:
        region_pil = Image.fromarray(region_arr)
        preprocessed = apply_preprocess(region_pil, active.preprocess)
        raw_txt = o_fn(
            preprocessed,
            lang=lang,
            psm=active.psm,
            tesseract_cmd=tesseract_cmd,
        )
        cleaned = fix_law_numbers(raw_txt, lang=lang)
        if cleaned.strip():
            region_texts.append(cleaned.strip())

    combined = "\n\n".join(region_texts)
    return PageText(number=page_number, text=combined)


def _parse_pages_spec(raw: str | None) -> list[int] | None:
    """Parse --pages spec like '1-3,7' into ordered unique 1-based page integers."""
    if raw is None:
        return None
    if not raw.strip():
        raise ValueError("--pages must not be empty")
    pages: list[int] = []
    seen: set[int] = set()
    for part in raw.split(","):
        cleaned = part.strip()
        if "-" in cleaned:
            a_str, sep, b_str = cleaned.partition("-")
            if not sep or not a_str.isdigit() or not b_str.isdigit():
                raise ValueError(f"Invalid page range: {part!r}")
            first, last = int(a_str), int(b_str)
            if first < 1 or last < first:
                raise ValueError(f"Invalid page range: {part!r}")
            nums = range(first, last + 1)
        elif cleaned.isdigit() and int(cleaned) >= 1:
            nums = (int(cleaned),)
        else:
            raise ValueError(f"Invalid page number: {part!r}")
        for num in nums:
            if num not in seen:
                seen.add(num)
                pages.append(num)
    return pages


def _build_ocr_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for python -m app.f1_collect.ocr."""
    parser = argparse.ArgumentParser(description="Extract OCR text from PDF pages.")
    parser.add_argument("--pdf", type=Path, required=True, help="Path to target PDF")
    parser.add_argument("--pages", default=None, help="Page list/ranges, e.g. 1-3,7")
    parser.add_argument("--lang", default="ara", help="Tesseract language code(s)")
    parser.add_argument("--variant", default=None, help="Variant name, e.g. d300_otsu_psm3")
    parser.add_argument(
        "--multi-column", action="store_true", help="Apply two-column layout detection"
    )
    parser.add_argument("--out", type=Path, default=Path("data/interim/ocr"))
    return parser


def _write_ocr_files(pdf_path: Path, extracted: Sequence[PageText], out_dir: Path) -> None:
    """Write extracted OCR pages to UTF-8 LF text files and print counts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for page in extracted:
        target = out_dir / f"{pdf_path.stem}_p{page.number:03d}.txt"
        target.write_text(page.text, encoding="utf-8", newline="\n")
        print(f"{target.name}: {len(page.text)} chars")


# @feature F1.3  main - CLI entrypoint for OCR extraction of PDF pages
# @tests   backend/tests/f1_collect/test_ocr.py
# @demo    make demo F=F1.2
def main(argv: list[str] | None = None) -> int:
    """Run OCR on selected PDF pages and write <stem>_p<NNN>.txt files.

    Inputs: optional argv list (defaults to sys.argv[1:]).
    Outputs: exit code 0 on success, 2 when Tesseract is unavailable or args invalid.
    Example: main(["--pdf", "data/raw/A1990017.pdf", "--pages", "1"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[3]
    args = _build_ocr_parser().parse_args(argv if argv is not None else sys.argv[1:])
    pdf_path = args.pdf if args.pdf.is_absolute() else repo_root / args.pdf
    out_dir = args.out if args.out.is_absolute() else repo_root / args.out
    try:
        pages = _parse_pages_spec(args.pages)
        variant = parse_variant_name(args.variant) if args.variant else None
        if not pdf_path.is_file():
            raise ValueError(f"PDF not found: {pdf_path}")
        if args.multi_column:
            target_nums = pages if pages is not None else _all_page_numbers(pdf_path)
            extracted = [
                ocr_page_multi_column(
                    pdf_path,
                    p_num,
                    lang=args.lang,
                    variant=variant,
                    tesseract_cmd=get_settings().tesseract_cmd,
                )
                for p_num in target_nums
            ]
        else:
            extracted = extract_pages_ocr(
                pdf_path,
                pages=pages,
                variant=variant,
                lang=args.lang,
                tesseract_cmd=get_settings().tesseract_cmd,
            )
        _write_ocr_files(pdf_path, extracted, out_dir)
        return 0
    except (OcrUnavailable, ValueError) as exc:
        print(f"Error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
