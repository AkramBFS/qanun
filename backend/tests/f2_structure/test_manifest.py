"""Tests for manifest loading and validation rules (Feature F2.3)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.f2_structure.manifest import (
    AmendingText,
    DocumentMeta,
    Manifest,
    SourceMeta,
    TextMeta,
    load_manifest,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
EXAMPLE_MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "loi90-11.manifest.example.json"
REAL_MANIFEST_PATH = REPO_ROOT / "data" / "manifests" / "loi90-11.manifest.json"


def test_load_example_manifest() -> None:
    """Verify loading the committed example manifest file."""
    manifest = load_manifest(EXAMPLE_MANIFEST_PATH)
    assert manifest.manifest_version == 1
    assert manifest.source.name == "FAKE_SOURCE"
    assert manifest.document.kind == "consolidated_text"
    assert "main" in manifest.texts
    assert manifest.texts["main"].ref_key == "fake-law-01"
    assert len(manifest.amended_by) == 1


def test_load_real_manifest_if_present() -> None:
    """Verify loading the real manifest file if present on disk."""
    if not REAL_MANIFEST_PATH.is_file():
        pytest.skip("Real manifest not present on disk")
    manifest = load_manifest(REAL_MANIFEST_PATH)
    assert manifest.manifest_version == 1
    assert "main" in manifest.texts


def test_validator_source_name_rejects_fill() -> None:
    """Verify source.name starting with 'FILL' is rejected."""
    with pytest.raises(ValidationError) as exc:
        SourceMeta(name="FILL: placeholder origin")
    assert "FILL" in str(exc.value)


def test_validator_invalid_date_format() -> None:
    """Verify non-ISO date formats are rejected."""
    with pytest.raises(ValidationError):
        TextMeta(ref_key="law-1", kind="loi", norm_rank=2, date_signed="1990-4-21")
    with pytest.raises(ValidationError):
        AmendingText(
            ref_key="amd-1",
            kind="loi",
            number="1",
            date_signed="1990-13-40",
            norm_rank=2,
            evidence="snippet",
        )


def test_validator_norm_rank_range() -> None:
    """Verify norm_rank outside 1..5 is rejected."""
    with pytest.raises(ValidationError):
        TextMeta(ref_key="law-1", kind="loi", norm_rank=0)
    with pytest.raises(ValidationError):
        TextMeta(ref_key="law-1", kind="loi", norm_rank=6)


def test_validator_ref_key_regex() -> None:
    """Verify ref_key must match ^[a-z0-9][a-z0-9-]*$."""
    with pytest.raises(ValidationError):
        TextMeta(ref_key="Loi_90_11", kind="loi", norm_rank=2)
    with pytest.raises(ValidationError):
        TextMeta(ref_key="-leading-hyphen", kind="loi", norm_rank=2)
    with pytest.raises(ValidationError):
        TextMeta(ref_key="has space", kind="loi", norm_rank=2)


def test_validator_duplicate_ref_keys_across_manifest() -> None:
    """Verify duplicate ref_keys across texts and amended_by are rejected."""
    src = SourceMeta(name="Test Source")
    doc = DocumentMeta(kind="consolidated_text", language="fr", extraction_method="text_layer")
    texts = {
        "main": TextMeta(ref_key="shared-key", kind="loi", norm_rank=2),
    }
    amended_by = [
        AmendingText(
            ref_key="shared-key",
            kind="loi",
            number="91-29",
            date_signed="1991-12-21",
            norm_rank=2,
            evidence="evidence",
        )
    ]
    with pytest.raises(ValidationError) as exc:
        Manifest(
            manifest_version=1,
            source=src,
            document=doc,
            texts=texts,
            amended_by=amended_by,
        )
    assert "Duplicate ref_key" in str(exc.value)


def test_validator_kind_allowed_set() -> None:
    """Verify invalid kind not in schema set is rejected."""
    with pytest.raises(ValidationError):
        TextMeta(ref_key="valid-key", kind="unknown_kind", norm_rank=2)


def test_validator_missing_main_text() -> None:
    """Verify manifest texts dictionary without 'main' is rejected."""
    src = SourceMeta(name="Test Source")
    doc = DocumentMeta(kind="consolidated_text", language="fr", extraction_method="text_layer")
    texts = {
        "front": TextMeta(ref_key="front-key", kind="constitution", norm_rank=1),
    }
    with pytest.raises(ValidationError) as exc:
        Manifest(manifest_version=1, source=src, document=doc, texts=texts)
    assert "'main' text" in str(exc.value)
