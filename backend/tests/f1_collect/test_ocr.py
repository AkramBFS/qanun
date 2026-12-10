"""Tests for PDF rendering, preprocessing, and Tesseract wrapper (Feature F1.3)."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

import app.f1_collect.ocr as ocr_mod
from app.f1_collect.ocr import (
    CV2_PREPROCESSORS,
    PREPROCESSORS,
    OcrUnavailable,
    OcrVariant,
    apply_preprocess,
    cv2_available,
    default_variants,
    estimate_skew,
    extract_pages_ocr,
    load_chosen_variant,
    main,
    ocr_page,
    otsu_threshold,
    parse_variant_name,
    render_page,
    run_tesseract,
    variant_name,
)


def _make_1page_pdf(path: Path) -> Path:
    """Create a 1-page synthetic PDF with PyMuPDF for rendering and CLI tests."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "FAKE page 1 text for OCR test")
    doc.save(str(path))
    doc.close()
    return path


def test_variant_names_and_default_variants(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify variant round-trip parsing across ALL preprocessors and default grid filtering."""
    for prep in PREPROCESSORS:
        v = OcrVariant(300, prep, 3)
        name = variant_name(v)
        assert name == f"d300_{prep}_psm3"
        assert parse_variant_name(name) == v

    for bad in ("", "300_raw_3", "d300_unknown_psm3", "d50_raw_psm3", "d300_raw_psm99"):
        with pytest.raises(ValueError):
            parse_variant_name(bad)

    monkeypatch.setattr(ocr_mod, "cv2_available", lambda: False)
    grid = default_variants()
    assert len(grid) == 14
    assert grid[0] == OcrVariant(200, "raw", 3)
    assert grid[1] == OcrVariant(200, "gray", 3)
    assert grid[7] == OcrVariant(300, "raw", 3)
    assert grid[-1] == OcrVariant(300, "deskew_otsu", 3)

    monkeypatch.setattr(ocr_mod, "cv2_available", lambda: True)
    full_grid = default_variants()
    assert len(full_grid) == 20
    assert full_grid[-1] == OcrVariant(300, "denoise_clahe_x1.5", 3)


def test_cv2_available_respects_sys_modules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify cv2_available() reflects missing and present cv2 modules cleanly."""
    monkeypatch.setitem(sys.modules, "cv2", None)
    assert cv2_available() is False
    monkeypatch.setitem(sys.modules, "cv2", SimpleNamespace())
    assert cv2_available() is True


def test_render_page_dpi_scaling_and_bounds(tmp_path: Path) -> None:
    """300 DPI render width is within 1 px of twice 150 DPI width; bad args raise."""
    pytest.importorskip("PIL")
    pdf_path = _make_1page_pdf(tmp_path / "sample.pdf")
    img_150 = render_page(pdf_path, 1, 150)
    img_300 = render_page(pdf_path, 1, 300)
    assert img_150.mode == "RGB"
    assert img_300.mode == "RGB"
    assert abs(img_300.width - 2 * img_150.width) <= 1

    for bad_page in (0, 2):
        with pytest.raises(ValueError):
            render_page(pdf_path, bad_page, 150)
    for bad_dpi in (71, 601):
        with pytest.raises(ValueError):
            render_page(pdf_path, 1, bad_dpi)


def test_otsu_threshold_bimodal_and_uniform() -> None:
    """Otsu threshold separates bimodal 50/200 levels and returns 128 on uniform images."""
    Image = pytest.importorskip("PIL.Image")

    uniform = Image.new("L", (40, 40), 90)
    assert otsu_threshold(uniform) == 128

    rng = random.Random(123)
    bimodal = Image.new("L", (100, 100), 50)
    pixels = []
    for y in range(100):
        for _x in range(100):
            base = 50 if y < 50 else 200
            pixels.append(max(0, min(255, base + rng.randint(-5, 5))))
    bimodal.putdata(pixels)
    thresh = otsu_threshold(bimodal)
    assert 50 < thresh < 200


def test_apply_preprocess_modes_sizes_and_binarization() -> None:
    """Non-cv2 preprocessors preserve size, return expected modes, and reject unknown names."""
    Image = pytest.importorskip("PIL.Image")
    src = Image.new("RGB", (64, 48), (240, 240, 240))
    for x in range(10, 50):
        src.putpixel((x, 20), (20, 20, 20))

    for prep in PREPROCESSORS:
        if prep in CV2_PREPROCESSORS:
            continue
        out = apply_preprocess(src, prep)
        assert out.size == (64, 48)
        expected_mode = "RGB" if prep == "raw" else "L"
        assert out.mode == expected_mode

    otsu_out = apply_preprocess(src, "otsu")
    assert set(otsu_out.tobytes()).issubset({0, 255})

    with pytest.raises(ValueError):
        apply_preprocess(src, "does_not_exist")


def test_apply_preprocess_cv2_variants() -> None:
    """Optional cv2 preprocessors run when OpenCV is installed and resize x1.5 cleanly."""
    pytest.importorskip("cv2")
    Image = pytest.importorskip("PIL.Image")
    src = Image.new("RGB", (64, 48), (240, 240, 240))
    for x in range(10, 50):
        src.putpixel((x, 20), (20, 20, 20))

    for prep in CV2_PREPROCESSORS:
        out = apply_preprocess(src, prep)
        assert out.mode == "L"
        expected_size = (96, 72) if prep == "denoise_clahe_x1.5" else (64, 48)
        assert out.size == expected_size


def test_apply_preprocess_cv2_missing_raises_ocr_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing cv2 raises OcrUnavailable naming opencv-python-headless on CLAHE variants."""
    Image = pytest.importorskip("PIL.Image")
    src = Image.new("RGB", (64, 48), (240, 240, 240))
    monkeypatch.setitem(sys.modules, "cv2", None)
    for prep in CV2_PREPROCESSORS:
        with pytest.raises(OcrUnavailable, match="opencv-python-headless"):
            apply_preprocess(src, prep)


def test_layout_import_without_cv2(monkeypatch: pytest.MonkeyPatch) -> None:
    """Importing app.f1_collect.layout succeeds without cv2; calls raise OcrUnavailable."""
    import importlib

    import numpy as np

    monkeypatch.setitem(sys.modules, "cv2", None)
    sys.modules.pop("app.f1_collect.layout", None)
    layout_mod = importlib.import_module("app.f1_collect.layout")
    arr = np.ones((40, 40), dtype=np.uint8) * 255
    with pytest.raises(OcrUnavailable, match="opencv-python-headless"):
        layout_mod.detect_layout(arr)


def test_estimate_skew_detects_and_deskews_rotated_bars() -> None:
    """Horizontal black bars rotated +1.5 deg yield skew ~ -1.5 and ~ 0 after deskew."""
    Image = pytest.importorskip("PIL.Image")
    ImageDraw = pytest.importorskip("PIL.ImageDraw")

    img = Image.new("L", (900, 1200), 255)
    draw = ImageDraw.Draw(img)
    for row in range(20):
        y = 120 + row * 48
        draw.rectangle([80, y, 820, y + 10], fill=0)

    skewed = img.rotate(1.5, resample=Image.Resampling.BILINEAR, fillcolor=255)
    detected = estimate_skew(skewed)
    assert abs(detected - (-1.5)) <= 0.5

    deskewed = apply_preprocess(skewed, "deskew_autocontrast")
    residual = estimate_skew(deskewed)
    assert abs(residual) <= 0.5


def test_run_tesseract_unavailable_and_fake_module(monkeypatch: pytest.MonkeyPatch) -> None:
    """run_tesseract raises OcrUnavailable when missing and passes config/lang when present."""
    Image = pytest.importorskip("PIL.Image")
    img = Image.new("L", (20, 20), 255)

    monkeypatch.setitem(sys.modules, "pytesseract", None)
    with pytest.raises(OcrUnavailable, match="UB Mannheim"):
        run_tesseract(img, lang="ara")

    calls: list[tuple[str, str, float]] = []

    class _FakeNotFound(Exception):
        pass

    class _FakeErr(Exception):
        pass

    fake_tess = SimpleNamespace(
        TesseractNotFoundError=_FakeNotFound,
        TesseractError=_FakeErr,
        pytesseract=SimpleNamespace(tesseract_cmd=""),
        get_languages=lambda config="": ["eng", "ara"],
        image_to_string=lambda _im, lang, config, timeout: (
            calls.append((lang, config, timeout)) or "FAKE OCR TEXT"
        ),
    )
    monkeypatch.setitem(sys.modules, "pytesseract", fake_tess)

    text = run_tesseract(img, lang="ara", psm=6, oem=1, tesseract_cmd="C:/tess.exe", timeout_s=45.0)
    assert text == "FAKE OCR TEXT"
    assert fake_tess.pytesseract.tesseract_cmd == "C:/tess.exe"
    assert calls == [("ara", "--oem 1 --psm 6", 45.0)]

    with pytest.raises(OcrUnavailable, match="fra"):
        run_tesseract(img, lang="ara+fra")


def test_extract_pages_ocr_load_chosen_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Test ocr_page, extract_pages_ocr, load_chosen_variant, and CLI main with hooks."""
    Image = pytest.importorskip("PIL.Image")
    pdf_path = _make_1page_pdf(tmp_path / "A1990017.pdf")
    # Add a second page
    doc = pymupdf.open(str(pdf_path))
    doc.new_page().insert_text((72, 72), "FAKE page 2")
    two_page_pdf = tmp_path / "A1990018.pdf"
    doc.save(str(two_page_pdf))
    doc.close()

    chosen_file = tmp_path / "ocr.chosen.json"
    assert load_chosen_variant(chosen_file) is None
    chosen_file.write_text(json.dumps({"variant": "d200_otsu_psm3"}), encoding="utf-8")
    assert load_chosen_variant(chosen_file) == OcrVariant(200, "otsu", 3)
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        load_chosen_variant(bad_file)

    seen_calls: list[tuple[int, str, int]] = []
    seen_dpis: list[int] = []

    def _fake_render(_pdf: Path, page_num: int, dpi: int):
        seen_dpis.append(dpi)
        return Image.new("RGB", (30, 30), (255, 255, 255))

    def _fake_ocr(_img, *, lang: str = "ara", psm: int = 3, tesseract_cmd: str = "") -> str:
        seen_calls.append((len(seen_calls) + 1, lang, psm))
        return f"FAKE PAGE {len(seen_calls)}"

    single = ocr_page(
        two_page_pdf, 2, OcrVariant(200, "gray", 6), render_fn=_fake_render, ocr_fn=_fake_ocr
    )
    assert single == "FAKE PAGE 1"

    # Simulate missing data/manifests/ocr.chosen.json so _default_variant uses its 300-dpi fallback
    monkeypatch.setattr(
        ocr_mod, "__file__", str(tmp_path / "backend" / "app" / "f1_collect" / "ocr.py")
    )
    extracted = extract_pages_ocr(two_page_pdf, pages=[2], render_fn=_fake_render, ocr_fn=_fake_ocr)
    assert [(p.number, p.text) for p in extracted] == [(2, "FAKE PAGE 2")]
    assert seen_dpis == [200, 300]
    assert seen_calls[-1] == (2, "ara", 3)

    # CLI main with monkeypatched _default_ocr_fn
    monkeypatch.setattr(
        ocr_mod,
        "_default_ocr_fn",
        lambda _im, *, lang="ara", psm=3, tesseract_cmd="": f"CLI_{lang}_{psm}",
    )
    out_dir = tmp_path / "ocr_out"
    rc = main(
        [
            "--pdf",
            str(two_page_pdf),
            "--pages",
            "1-2",
            "--lang",
            "ara",
            "--variant",
            "d200_gray_psm3",
            "--out",
            str(out_dir),
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert (out_dir / "A1990018_p001.txt").read_text(encoding="utf-8") == "CLI_ara_3"
    assert (out_dir / "A1990018_p002.txt").read_text(encoding="utf-8") == "CLI_ara_3"
    assert "A1990018_p001.txt: 9 chars" in out

    # CLI returns 2 when OcrUnavailable is raised
    def _raise_unavail(*_a, **_kw):
        raise OcrUnavailable("no tesseract")

    monkeypatch.setattr(ocr_mod, "_default_ocr_fn", _raise_unavail)
    rc_err = main(["--pdf", str(two_page_pdf), "--pages", "1", "--out", str(out_dir)])
    err_out = capsys.readouterr().out
    assert rc_err == 2 and "no tesseract" in err_out


def test_default_variant_uses_chosen_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify _default_variant reads data/manifests/ocr.chosen.json from the repo root.

    Inputs: tmp_path temporary directory, monkeypatch fixture.
    Outputs: None; asserts _default_variant returns OcrVariant(200, 'denoise_clahe_x1.5', 3).
    Example: pytest backend/tests/f1_collect/test_ocr.py -k test_default_variant_uses_chosen_file
    """
    chosen_path = tmp_path / "data" / "manifests" / "ocr.chosen.json"
    chosen_path.parent.mkdir(parents=True)
    chosen_path.write_text(
        json.dumps({"variant": "d200_denoise_clahe_x1.5_psm3"}),
        encoding="utf-8",
    )
    fake_ocr_file = tmp_path / "backend" / "app" / "f1_collect" / "ocr.py"
    monkeypatch.setattr(ocr_mod, "__file__", str(fake_ocr_file))
    assert ocr_mod._default_variant() == OcrVariant(200, "denoise_clahe_x1.5", 3)


def test_fix_law_numbers_and_merge_ocr_lines() -> None:
    """Verify OCR law number normalization and multi-variant line merging."""
    assert ocr_mod.fix_law_numbers("loi n° 9O-1l du 21 avril", lang="fra") == (
        "loi n° 90-11 du 21 avril"
    )
    assert ocr_mod.fix_law_numbers("قانون رقم ٩٠-١١", lang="ara") == "قانون رقم 90-11"

    assert ocr_mod.merge_ocr_lines([]) == []
    assert ocr_mod.merge_ocr_lines([[], []]) == []
    merged_single = ocr_mod.merge_ocr_lines([["loi n° 9O-11"]], lang="fra")
    assert merged_single == ["loi n° 90-11"]
    merged_multi = ocr_mod.merge_ocr_lines(
        [["Art. 1", "loi n° 9O-11"], ["Art. 1er", ""]], lang="fra"
    )
    assert merged_multi == ["Art. 1er", "loi n° 90-11"]


def test_layout_detect_split_debug_html_and_multicolumn(tmp_path: Path) -> None:
    """Verify layout detection, AR/FR region reading order, HTML compare, and multi-column OCR."""
    pytest.importorskip("cv2")
    Image = pytest.importorskip("PIL.Image")
    import numpy as np

    from app.f1_collect.layout import (
        PageLayout,
        build_compare_html,
        detect_layout,
        save_layout_debug,
        split_regions,
    )

    # 3D array rejected cleanly
    with pytest.raises(ValueError, match="2D grayscale"):
        detect_layout(np.zeros((40, 40, 3), dtype=np.uint8))

    # Too small returns none
    assert detect_layout(np.zeros((10, 10), dtype=np.uint8)).method == "none"

    # Vertical rule synthetic gazette page
    canvas = np.full((400, 400), 255, dtype=np.uint8)
    canvas[40:380, 198:202] = 0
    layout = detect_layout(canvas)
    assert layout.method == "vertical_rule"
    assert layout.split_x_ratio is not None and 0.45 <= layout.split_x_ratio <= 0.55

    # Reading order: French left->right, Arabic right->left
    fr_regs = split_regions(canvas, layout, lang="fra")
    ar_regs = split_regions(canvas, layout, lang="ara")
    assert [name for name, _ in fr_regs] == ["header", "left", "right"]
    assert [name for name, _ in ar_regs] == ["header", "right", "left"]
    assert split_regions(canvas, PageLayout("none", None, None, None))[0][0] == "full"

    dbg_path = tmp_path / "dbg.jpg"
    save_layout_debug(dbg_path, canvas, layout)
    assert dbg_path.is_file()

    html_path = build_compare_html(
        canvas, 1, [("right", ["<نص>"]), ("left", ["texte"])], tmp_path / "cmp.html", lang="ara"
    )
    html_txt = html_path.read_text(encoding="utf-8")
    assert 'dir="rtl"' in html_txt and "&lt;نص&gt;" in html_txt

    # ocr_page_multi_column uses variant.dpi when dpi=None and orders regions by language
    seen_dpis: list[int] = []
    img = Image.fromarray(canvas).convert("RGB")

    def _fake_render(_pdf: Path, _p: int, dpi: int):
        seen_dpis.append(dpi)
        return img

    counter = {"n": 0}

    def _fake_ocr(_im, *, lang: str = "ara", psm: int = 3, tesseract_cmd: str = "") -> str:
        counter["n"] += 1
        return f"R{counter['n']} قانون رقم ٩٠-١١"

    page = ocr_mod.ocr_page_multi_column(
        tmp_path / "dummy.pdf",
        1,
        lang="ara",
        variant=OcrVariant(200, "gray", 3),
        render_fn=_fake_render,
        ocr_fn=_fake_ocr,
    )
    assert seen_dpis == [200]
    assert "قانون رقم 90-11" in page.text
    assert page.number == 1
