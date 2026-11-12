"""Corpus document manifest models and loader (Feature F2.3)."""

import datetime
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

REF_KEY_REGEX = re.compile(r"^[a-z0-9][a-z0-9-]*$")

ALLOWED_KINDS = frozenset(
    {
        "constitution",
        "loi",
        "ordonnance",
        "decret_legislatif",
        "decret_presidentiel",
        "decret_executif",
        "arrete",
        "circulaire",
        "other",
    }
)


def _validate_iso_date(value: str | None, field_name: str) -> None:
    """Validate ISO-8601 date format YYYY-MM-DD."""
    if value is not None:
        try:
            datetime.date.fromisoformat(value)
        except ValueError as e:
            raise ValueError(
                f"Field '{field_name}' must be in YYYY-MM-DD format, got: {value!r}"
            ) from e


def _validate_ref_key_str(value: str, field_name: str) -> None:
    """Validate that ref_key string matches ^[a-z0-9][a-z0-9-]*$."""
    if not REF_KEY_REGEX.match(value):
        raise ValueError(f"Field '{field_name}' must match ^[a-z0-9][a-z0-9-]*$, got: {value!r}")


def _validate_kind_str(value: str, field_name: str) -> None:
    """Validate that kind is in the schema's allowed set."""
    if value not in ALLOWED_KINDS:
        allowed = sorted(ALLOWED_KINDS)
        raise ValueError(
            f"Field '{field_name}' kind '{value}' is not allowed, must be one of {allowed}"
        )


# @feature F2.3  SourceMeta - metadata for document acquisition source
# @tests   backend/tests/f2_structure/test_manifest.py
# @demo    make demo F=X2
class SourceMeta(BaseModel):
    """Metadata describing the origin of a corpus document.

    Inputs:
        name: Name of the publishing source, e.g. 'Journal officiel'.
        base_url: Optional source website URL.
        licence: Licence string, e.g. 'Public Domain'.
        robots_allowed: Optional crawl permission flag.
        notes: Contextual notes on acquisition.

    Outputs:
        Configured SourceMeta instance.

    Example:
        >>> s = SourceMeta(name="Official Gazette")
        >>> s.name
        'Official Gazette'
    """

    name: str
    base_url: str | None = None
    licence: str | None = None
    robots_allowed: bool | int | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def _validate_name_not_fill(cls, v: str) -> str:
        if v.startswith("FILL"):
            raise ValueError("source.name must not start with 'FILL'")
        return v


# @feature F2.3  DocumentMeta - metadata for a physical or electronic document file
# @tests   backend/tests/f2_structure/test_manifest.py
# @demo    make demo F=X2
class DocumentMeta(BaseModel):
    """Metadata describing a file or gazette issue artifact.

    Inputs:
        kind: Document classification ('jo_issue', 'consolidated_text', 'other').
        title: Title of the document.
        language: Language code ('fr' or 'ar').
        url: Original file download URL.
        extraction_method: 'text_layer', 'ocr', or 'manual'.

    Outputs:
        Configured DocumentMeta instance.

    Example:
        >>> d = DocumentMeta(
        ...     kind="consolidated_text", language="fr", extraction_method="text_layer"
        ... )
        >>> d.kind
        'consolidated_text'
    """

    kind: Literal["jo_issue", "consolidated_text", "other"]
    title: str | None = None
    language: Literal["fr", "ar"]
    url: str | None = None
    extraction_method: Literal["text_layer", "ocr", "manual"]


# @feature F2.3  TextMeta - metadata for an individual legal enactment
# @tests   backend/tests/f2_structure/test_manifest.py
# @demo    make demo F=X2
class TextMeta(BaseModel):
    """Metadata describing a legal text within the document.

    Inputs:
        ref_key: Unique slug key, e.g. 'loi-90-11'.
        kind: Statutory type ('loi', 'constitution', etc.).
        number: Statutory enactment number, e.g. '90-11'.
        date_signed: Enactment date in YYYY-MM-DD.
        title: Statutory title.
        norm_rank: Hierarchy rank from 1 to 5.
        is_consolidated: True if text incorporates subsequent amendments.
        snapshot_not_before: Lower bound date of consolidation.
        notes: Editorial notes.

    Outputs:
        Configured TextMeta instance.

    Example:
        >>> t = TextMeta(ref_key="loi-90-11", kind="loi", norm_rank=2)
        >>> t.ref_key
        'loi-90-11'
    """

    ref_key: str
    kind: str
    number: str | None = None
    date_signed: str | None = None
    title: str | None = None
    norm_rank: int = Field(ge=1, le=5)
    is_consolidated: bool = False
    snapshot_not_before: str | None = None
    notes: str | None = None

    @field_validator("ref_key")
    @classmethod
    def _check_ref_key(cls, v: str) -> str:
        _validate_ref_key_str(v, "ref_key")
        return v

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, v: str) -> str:
        _validate_kind_str(v, "kind")
        return v

    @field_validator("date_signed")
    @classmethod
    def _check_date_signed(cls, v: str | None) -> str | None:
        _validate_iso_date(v, "date_signed")
        return v

    @field_validator("snapshot_not_before")
    @classmethod
    def _check_snapshot_not_before(cls, v: str | None) -> str | None:
        _validate_iso_date(v, "snapshot_not_before")
        return v


# @feature F2.3  AmendingText - metadata for an amending enactment listed in header
# @tests   backend/tests/f2_structure/test_manifest.py
# @demo    make demo F=X2
class AmendingText(BaseModel):
    """Reference to an enactment that amended or modified the law.

    Inputs:
        ref_key: Unique slug key for amending text.
        kind: Enactment type ('loi', 'ordonnance', etc.).
        number: Identifier number, e.g. '91-29'.
        date_signed: Enactment date in YYYY-MM-DD.
        norm_rank: Hierarchy rank from 1 to 5.
        evidence: Textual snippet citing the amending act.

    Outputs:
        Configured AmendingText instance.

    Example:
        >>> a = AmendingText(
        ...     ref_key="loi-91-29", kind="loi", number="91-29",
        ...     date_signed="1991-12-21", norm_rank=2, evidence="la loi n° 91-29"
        ... )
        >>> a.ref_key
        'loi-91-29'
    """

    ref_key: str
    kind: str
    number: str
    date_signed: str
    norm_rank: int = Field(ge=1, le=5)
    evidence: str

    @field_validator("ref_key")
    @classmethod
    def _check_ref_key(cls, v: str) -> str:
        _validate_ref_key_str(v, "ref_key")
        return v

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, v: str) -> str:
        _validate_kind_str(v, "kind")
        return v

    @field_validator("date_signed")
    @classmethod
    def _check_date_signed(cls, v: str) -> str:
        _validate_iso_date(v, "date_signed")
        return v


# @feature F2.3  Manifest - comprehensive corpus document manifest container
# @tests   backend/tests/f2_structure/test_manifest.py
# @demo    make demo F=X2
class Manifest(BaseModel):
    """Top-level container for document metadata and statutory units.

    Inputs:
        manifest_version: Version integer, must equal 1.
        source: SourceMeta origin metadata.
        document: DocumentMeta file metadata.
        texts: Mapping of texts (requires 'main', optional 'front').
        amended_by: Sequence of amending enactments.

    Outputs:
        Configured Manifest instance.

    Example:
        >>> m = Manifest(manifest_version=1, source=..., document=..., texts=...)
        >>> m.manifest_version
        1
    """

    manifest_version: Literal[1]
    source: SourceMeta
    document: DocumentMeta
    texts: dict[str, TextMeta]
    amended_by: list[AmendingText] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_manifest_consistency(self) -> "Manifest":
        if "main" not in self.texts:
            raise ValueError("Manifest texts dictionary must contain 'main' text")

        # Ref keys must be unique across all texts and amended_by entries
        all_keys: list[str] = [t.ref_key for t in self.texts.values()]
        for amd in self.amended_by:
            all_keys.append(amd.ref_key)

        duplicates = [k for k in set(all_keys) if all_keys.count(k) > 1]
        if duplicates:
            raise ValueError(
                f"Duplicate ref_key values found across manifest: {sorted(duplicates)}"
            )

        return self


# @feature F2.3  load_manifest - parses and validates a JSON manifest file
# @tests   backend/tests/f2_structure/test_manifest.py
# @demo    make demo F=X2
def load_manifest(path: Path | str) -> Manifest:
    """Load, parse, and validate a JSON corpus manifest from disk.

    Inputs:
        path: Path or string to the .manifest.json file.

    Outputs:
        Validated Manifest model instance.

    Example:
        >>> m = load_manifest("data/manifests/loi90-11.manifest.example.json")
        >>> m.manifest_version
        1
    """
    manifest_path = Path(path)
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest file not found: {manifest_path}")

    content = manifest_path.read_text(encoding="utf-8")
    return Manifest.model_validate_json(content)
