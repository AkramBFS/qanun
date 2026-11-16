"""Tests for OCR evaluation harness, ranking, caching, and report rendering (Feature F1.3)."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf
import pytest

import app.f1_collect.ocr_eval as ocr_eval_mod
from app.f1_collect.ocr import OcrVariant
from app.f1_collect.ocr_eval import (
    ReferencePage,
    choose_variant,
    chosen_payload,
    evaluate_variants,
    load_reference_pages,
    main,
    render_report,
)


def _create_tiny_pdf(path: Path, num_pages: int = 1) -> Path:
    """Create a tiny synthetic PDF using PyMuPDF."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for i in range(num_pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"FAKE page {i + 1}")
    doc.save(str(path))
    doc.close()
    return path


def test_load_reference_pages_valid_and_errors(tmp_path: Path) -> None:
    """Load sorted references, ignore unrelated files, fail on missing PDF or empty text."""
    ref_dir = tmp_path / "ocr_reference"
    raw_dir = tmp_path / "raw"
    ref_dir.mkdir()
    raw_dir.mkdir()
    _create_tiny_pdf(raw_dir / "A1990017.pdf", 3)

    (ref_dir / "README.md").write_text("ignored guide", encoding="utf-8")
    (ref_dir / "A1990017_p003.txt").write_text("FAKE ref page 3: 90-11", encoding="utf-8")
    (ref_dir / "A1990017_p001.txt").write_text("FAKE ref page 1: 21", encoding="utf-8")

    pages = load_reference_pages(ref_dir, raw_dir)
    assert [(p.source_file.name, p.page_number) for p in pages] == [
        ("A1990017_p001.txt", 1),
        ("A1990017_p003.txt", 3),
    ]

    (ref_dir / "A1991068_p001.txt").write_text("missing pdf", encoding="utf-8")
    with pytest.raises(ValueError, match="A1991068_p001.txt"):
        load_reference_pages(ref_dir, raw_dir)
    (ref_dir / "A1991068_p001.txt").unlink()

    (ref_dir / "A1990017_p002.txt").write_text("   \n", encoding="utf-8")
    with pytest.raises(ValueError, match="A1990017_p002.txt"):
        load_reference_pages(ref_dir, raw_dir)


def test_evaluate_variants_ranking_tiebreakers_and_cache(tmp_path: Path) -> None:
    """Verify ranking rule (number recall -> digit CER -> CER -> seconds) and OCR cache."""
    pdf = _create_tiny_pdf(tmp_path / "A1990017.pdf", 1)
    page = ReferencePage(pdf, 1, "FAKE text 1990 and 21", tmp_path / "A1990017_p001.txt")

    v_perfect_num = OcrVariant(300, "otsu", 3)
    v_worse_cer_tie = OcrVariant(300, "gray", 3)
    v_one_digit_err = OcrVariant(300, "raw", 3)
    v_two_digit_err = OcrVariant(200, "raw", 3)
    v_slower_tie = OcrVariant(200, "otsu", 3)

    outputs = {
        v_perfect_num: "FAKE text 1990 and 21",  # recall 1.0, digit_cer 0, cer 0
        v_worse_cer_tie: "FAKX text 1990 and 21",  # recall 1.0, digit_cer 0, cer > 0
        v_one_digit_err: "FAKE text 1996 and 21",  # recall 0.5, digit_cer 1/6
        v_two_digit_err: "FAKE text 1986 and 21",  # recall 0.5, digit_cer 2/6
        v_slower_tie: "FAKE text 1990 and 21",  # recall 1.0, digit_cer 0, cer 0, slower
    }
    durations = {
        v_perfect_num: 1.0,
        v_worse_cer_tie: 0.5,
        v_one_digit_err: 0.2,
        v_two_digit_err: 0.1,
        v_slower_tie: 3.0,
    }
    now = 0.0

    def _clock() -> float:
        return now

    call_counts: dict[OcrVariant, int] = {}

    def _ocr_fn(_pg: ReferencePage, var: OcrVariant) -> str:
        nonlocal now
        call_counts[var] = call_counts.get(var, 0) + 1
        now += durations[var]
        return outputs[var]

    # Request v_perfect_num twice to verify cache prevents duplicate OCR work
    variants = [
        v_two_digit_err,
        v_slower_tie,
        v_one_digit_err,
        v_worse_cer_tie,
        v_perfect_num,
        v_perfect_num,
    ]
    results = evaluate_variants([page], variants, ocr_fn=_ocr_fn, clock=_clock)
    assert call_counts[v_perfect_num] == 1

    # Check exact tie-breaking order (excluding the duplicate entry)
    unique_results = results[:-1]
    from app.f1_collect.ocr_eval import variant_sort_key

    ordered = [r.variant for r in sorted(unique_results, key=variant_sort_key)]
    assert ordered == [
        v_perfect_num,
        v_slower_tie,
        v_worse_cer_tie,
        v_one_digit_err,
        v_two_digit_err,
    ]
    assert choose_variant(unique_results).variant == v_perfect_num

    # Number recall beats better CER
    v_bad_cer_good_nums = OcrVariant(200, "gray", 3)
    res_pair = evaluate_variants(
        [page],
        [v_bad_cer_good_nums, v_one_digit_err],
        ocr_fn=lambda _p, v: (
            "XXXX XXXX 1990 XXX 21" if v == v_bad_cer_good_nums else "FAKE text 1996 and 21"
        ),
        clock=lambda: 0.0,
    )
    assert choose_variant(res_pair).variant == v_bad_cer_good_nums


def test_render_report_and_chosen_payload(tmp_path: Path) -> None:
    """Verify report headings, 1-page warning, ranking order, MISSING markers, and determinism."""
    pdf = _create_tiny_pdf(tmp_path / "A1990017.pdf", 1)
    page = ReferencePage(pdf, 1, "FAKE art 90-11 year 1990", tmp_path / "A1990017_p001.txt")
    v_best = OcrVariant(300, "otsu", 3)
    v_base = OcrVariant(300, "raw", 3)
    results = evaluate_variants(
        [page],
        [v_base, v_best],
        ocr_fn=lambda _p, v: (
            "FAKE art 90-11 year 1996" if v == v_best else "FAKE art 99-11 year 1996"
        ),
        clock=lambda: 0.0,
    )
    md1 = render_report([page], results, tesseract_version="5.3.0")
    md2 = render_report([page], results, tesseract_version="5.3.0")
    assert md1 == md2
    assert md1.startswith(
        "Generated by ocr-eval. References are typed by hand; the OCR output is compared with them."
    )
    for heading in (
        "## Setup",
        "## Ranking",
        "## Best variant per page",
        "## Numeric tokens",
        "## Chosen preprocessing",
    ):
        assert heading in md1
    assert "too small to choose a preprocessing with confidence" in md1
    assert md1.index("d300_otsu_psm3") < md1.index("d300_raw_psm3")
    assert "| A1990017_p001.txt | 1 | 90-11 | OK | MISSING |" in md1
    assert "| A1990017_p001.txt | 2 | 1990 | MISSING | MISSING |" in md1
    assert "highest number recall, then lowest digit CER, then lowest CER, then fastest" in md1

    best = choose_variant(results)
    payload = chosen_payload(best, [page])
    assert set(payload.keys()) == {
        "variant",
        "dpi",
        "preprocess",
        "psm",
        "metrics",
        "reference_pages",
    }
    assert set(payload["metrics"].keys()) == {
        "cer",
        "wer",
        "number_recall",
        "number_precision",
        "digit_cer",
        "seconds",
    }
    assert payload["reference_pages"] == ["A1990017_p001.txt"]


def test_ocr_eval_cli_main_empty_and_write_chosen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """CLI returns 2 when empty, writes report/texts/chosen JSON, and caches duplicate variants."""
    ref_dir = tmp_path / "ocr_reference"
    raw_dir = tmp_path / "raw"
    ref_dir.mkdir()
    raw_dir.mkdir()
    out_report = tmp_path / "report.md"
    texts_dir = tmp_path / "texts"
    chosen_file = tmp_path / "manifests" / "ocr.chosen.json"

    rc_empty = main(["--reference", str(ref_dir), "--raw", str(raw_dir), "--out", str(out_report)])
    out_empty = capsys.readouterr().out
    assert rc_empty == 2
    assert "no reference pages in" in out_empty

    _create_tiny_pdf(raw_dir / "A1990017.pdf", 1)
    (ref_dir / "A1990017_p001.txt").write_text("FAKE ref 90-11", encoding="utf-8")

    calls: list[tuple[int, OcrVariant]] = []

    def _fake_ocr_for(
        page: ReferencePage, variant: OcrVariant, *, lang: str = "ara", tesseract_cmd: str = ""
    ) -> str:
        calls.append((page.page_number, variant))
        return "FAKE ref 90-11" if variant.preprocess == "otsu" else "FAKE ref 90-12"

    monkeypatch.setattr(ocr_eval_mod, "_ocr_for", _fake_ocr_for)
    monkeypatch.setattr(ocr_eval_mod, "_chosen_manifest_path", lambda _r: chosen_file)

    rc = main(
        [
            "--reference",
            str(ref_dir),
            "--raw",
            str(raw_dir),
            "--dpis",
            "200,200",
            "--preprocess",
            "raw,otsu",
            "--psms",
            "3",
            "--out",
            str(out_report),
            "--texts-dir",
            str(texts_dir),
            "--write-chosen",
        ]
    )
    out_ok = capsys.readouterr().out
    assert rc == 0
    assert "Chosen variant: d200_otsu_psm3" in out_ok
    assert out_report.is_file()
    assert (texts_dir / "A1990017_p001.d200_otsu_psm3.txt").is_file()
    assert chosen_file.is_file()
    loaded_chosen = json.loads(chosen_file.read_text(encoding="utf-8"))
    assert loaded_chosen["variant"] == "d200_otsu_psm3"
    # Only 2 unique variants despite --dpis 200,200
    assert len(calls) == 2
