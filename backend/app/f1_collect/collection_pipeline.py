"""End-to-end JORADP collection and relevance pipeline (F1.5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from app.common.config import Settings, get_settings, resolve_db_path
from app.common.migrate import db_init
from app.f1_collect.f1_5_splitter import (
    F1_5LegalEnactment as LegalEnactment,
)
from app.f1_collect.f1_5_splitter import (
    split_gazette_f1_5 as split_gazette,
)
from app.f1_collect.joradp import (
    CollectReport,
    HttpClient,
    IssueRef,
    MinIntervalLimiter,
    SourceConfig,
    _make_client,
    collect,
    issue_filename,
    load_source_config,
    parse_issue_spec,
    probe_pdf,
)
from app.f1_collect.ocr import extract_pages_ocr
from app.f1_collect.pdf_text import extract_pages
from app.f1_collect.relevance import RelevanceFilter, RelevanceResult


# @feature F1.5  EnactmentResult - one split enactment with its relevance decision
# @tests   backend/tests/f1_collect/test_collection_pipeline.py
# @demo    make demo F=F1.5
@dataclass
class EnactmentResult:
    """Relevance decision for one legal enactment."""

    source_document_id: int
    issue: IssueRef
    enactment: LegalEnactment
    decision: RelevanceResult


# @feature F1.5  PipelineIssueResult - outcome of collecting and filtering one JO issue
# @tests   backend/tests/f1_collect/test_collection_pipeline.py
# @demo    make demo F=F1.5
@dataclass
class PipelineIssueResult:
    """Processing summary for one downloaded issue."""

    issue: IssueRef
    status: str
    message: str = ""
    source_document_id: int | None = None
    extraction_method: str | None = None
    enactments_count: int = 0
    relevant_count: int = 0


# @feature F1.5  CollectionPipelineReport - totals and errors of one collection run
# @tests   backend/tests/f1_collect/test_collection_pipeline.py
# @demo    make demo F=F1.5
@dataclass
class CollectionPipelineReport:
    """Complete collection and relevance-filtering report."""

    collection: CollectReport
    issues: list[PipelineIssueResult] = field(default_factory=list)
    enactments: list[EnactmentResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    # @feature F1.5  documents_processed - number of enactments found in all issues
    # @tests   backend/tests/f1_collect/test_collection_pipeline.py
    # @demo    make demo F=F1.5
    @property
    def documents_processed(self) -> int:
        return sum(item.enactments_count for item in self.issues)

    # @feature F1.5  relevant_count - number of enactments kept as relevant
    # @tests   backend/tests/f1_collect/test_collection_pipeline.py
    # @demo    make demo F=F1.5
    @property
    def relevant_count(self) -> int:
        return sum(item.relevant_count for item in self.issues)


# @feature F1.5  CollectionPipeline - download, split and filter JO issues end to end
# @tests   backend/tests/f1_collect/test_collection_pipeline.py
# @demo    make demo F=F1.5
class CollectionPipeline:
    """Download JORADP issues, extract their text, split and classify enactments.

    Dependencies such as the HTTP client and relevance filter are injectable,
    allowing isolated tests without network access or real LLM calls.
    """

    def __init__(
        self,
        *,
        settings: Settings,
        source_config: SourceConfig,
        relevance_filter: RelevanceFilter,
        client: HttpClient,
        repo_root: Path,
        db_path: Path,
        out_dir: Path,
        log_path: Path | None = None,
    ) -> None:
        self.settings = settings
        self.source_config = source_config
        self.relevance_filter = relevance_filter
        self.client = client
        self.repo_root = repo_root.resolve()
        self.db_path = db_path
        self.out_dir = out_dir
        self.log_path = log_path

    # @feature F1.5  from_settings - builds the pipeline from configuration
    # @tests   backend/tests/f1_collect/test_collection_pipeline.py
    # @demo    make demo F=F1.5
    @classmethod
    def from_settings(
        cls,
        *,
        relevance_filter: RelevanceFilter,
        settings: Settings | None = None,
        client: HttpClient | None = None,
        repo_root: Path | None = None,
        config_path: Path | None = None,
        out_dir: Path | None = None,
        log_path: Path | None = None,
    ) -> "CollectionPipeline":
        """Build a pipeline using the project's normal configuration."""

        settings = settings or get_settings()
        root = (repo_root or Path(__file__).resolve().parents[3]).resolve()

        config_file = config_path or root / "data/manifests/joradp.sources.json"
        config_file = config_file if config_file.is_absolute() else root / config_file

        raw_dir = out_dir or root / "data/raw"
        raw_dir = raw_dir if raw_dir.is_absolute() else root / raw_dir

        log_file = log_path
        if log_file is not None and not log_file.is_absolute():
            log_file = root / log_file

        db_path = resolve_db_path(settings)

        return cls(
            settings=settings,
            source_config=load_source_config(config_file),
            relevance_filter=relevance_filter,
            client=client or _make_client(settings),
            repo_root=root,
            db_path=db_path,
            out_dir=raw_dir,
            log_path=log_file or root / "data/interim/collect_log.jsonl",
        )

    # @feature F1.5  run - runs collection on a list of JO issues
    # @tests   backend/tests/f1_collect/test_collection_pipeline.py
    # @demo    make demo F=F1.5
    def run(
        self,
        *,
        issues: str,
        editions: Sequence[str] = ("ar", "fr"),
        dry_run: bool = False,
    ) -> CollectionPipelineReport:
        """Run collection and relevance filtering for the requested issue spec.

        Example:
            run(issues="1990:17,1994:20-22", editions=("ar", "fr"))
        """

        issue_refs = parse_issue_spec(issues, editions)

        if not dry_run and not self.settings.collect_contact.strip():
            raise ValueError("COLLECT_CONTACT must be configured before downloading.")

        if not dry_run:
            db_init(self.db_path)

        contact = self.settings.collect_contact or "dry-run"
        user_agent = f"JurideazorStudentProject/0.1 (university coursework; contact: {contact})"

        collection_report = collect(
            issue_refs,
            self.source_config,
            db_path=self.db_path,
            out_dir=self.out_dir,
            client=self.client,
            user_agent=user_agent,
            limiter=MinIntervalLimiter(self.settings.collect_min_interval_s),
            timeout_s=self.settings.collect_timeout_s,
            max_retries=self.settings.collect_max_retries,
            log_path=self.log_path,
            repo_root=self.repo_root,
            dry_run=dry_run,
        )

        report = CollectionPipelineReport(collection=collection_report)

        # A dry run plans downloads only. It must not attempt PDF extraction.
        if dry_run:
            report.issues = [
                PipelineIssueResult(
                    issue=line.ref,
                    status=line.status,
                    message=line.message,
                )
                for line in collection_report.lines
            ]
            return report

        for line in collection_report.lines:
            issue_result = PipelineIssueResult(
                issue=line.ref,
                status=line.status,
                message=line.message,
                source_document_id=line.source_document_id,
                extraction_method=line.extraction_method,
            )
            report.issues.append(issue_result)

            # A registered document and an existing PDF are both required.
            if line.source_document_id is None:
                continue

            pdf_path = self.out_dir / issue_filename(line.ref)
            if not pdf_path.is_file():
                issue_result.status = "failed"
                issue_result.message = f"Downloaded PDF was not found: {pdf_path}"
                report.errors.append(issue_result.message)
                continue

            try:
                self._process_issue(
                    issue=line.ref,
                    pdf_path=pdf_path,
                    source_document_id=line.source_document_id,
                    issue_result=issue_result,
                    report=report,
                )
            except Exception as exc:
                issue_result.status = "processing_failed"
                issue_result.message = str(exc)
                report.errors.append(f"{issue_filename(line.ref)}: {exc}")

        return report

    def _process_issue(
        self,
        *,
        issue: IssueRef,
        pdf_path: Path,
        source_document_id: int,
        issue_result: PipelineIssueResult,
        report: CollectionPipelineReport,
    ) -> None:
        """Extract, split and classify one downloaded issue."""

        probe = probe_pdf(pdf_path)
        if not probe.ok:
            raise RuntimeError(f"PDF validation failed: {probe.error or 'unknown error'}")

        lang = "ara" if issue.edition == "ar" else "fra"

        if probe.extraction_method == "text_layer":
            pages = extract_pages(pdf_path)
        else:
            pages = extract_pages_ocr(
                pdf_path,
                lang=lang,
                tesseract_cmd=self.settings.tesseract_cmd,
            )

        if not pages:
            raise RuntimeError("No text could be extracted from the PDF.")

        enactments = split_gazette(pages, lang=lang)

        issue_result.extraction_method = probe.extraction_method
        issue_result.enactments_count = len(enactments)

        for enactment in enactments:
            decision = self.relevance_filter.classify(
                enactment.raw_text,
                title=enactment.title,
                doc_type=enactment.type_label,
            )

            report.enactments.append(
                EnactmentResult(
                    source_document_id=source_document_id,
                    issue=issue,
                    enactment=enactment,
                    decision=decision,
                )
            )

            if decision.relevant:
                issue_result.relevant_count += 1
