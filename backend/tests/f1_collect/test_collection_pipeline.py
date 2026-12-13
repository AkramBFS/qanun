"""Tests for F1.5 collection pipeline orchestration."""

from types import SimpleNamespace

import pytest

from app.f1_collect import collection_pipeline as module
from app.f1_collect.collection_pipeline import CollectionPipeline
from app.f1_collect.joradp import CollectLine, CollectReport, IssueRef


class FakeRelevanceFilter:
    def classify(self, text, *, title="", doc_type=""):
        return SimpleNamespace(relevant="labor" in text.lower())


class FakeClient:
    pass


def make_pipeline(tmp_path):
    settings = SimpleNamespace(
        collect_contact="test@example.com",
        collect_min_interval_s=0,
        collect_timeout_s=1,
        collect_max_retries=0,
        tesseract_cmd="",
    )

    return CollectionPipeline(
        settings=settings,
        source_config=object(),
        relevance_filter=FakeRelevanceFilter(),
        client=FakeClient(),
        repo_root=tmp_path,
        db_path=tmp_path / "test.sqlite",
        out_dir=tmp_path / "raw",
    )


def test_run_parses_issue_spec_and_editions(tmp_path, monkeypatch):
    pipeline = make_pipeline(tmp_path)
    captured = {}

    def fake_collect(issues, cfg, **kwargs):
        captured["issues"] = issues
        return CollectReport(lines=[])

    monkeypatch.setattr(module, "collect", fake_collect)

    report = pipeline.run(
        issues="1990:17",
        editions=("ar", "fr"),
        dry_run=True,
    )

    assert len(captured["issues"]) == 2
    assert captured["issues"][0] == IssueRef("ar", 1990, 17)
    assert captured["issues"][1] == IssueRef("fr", 1990, 17)
    assert report.documents_processed == 0


def test_run_rejects_empty_issue_spec(tmp_path):
    pipeline = make_pipeline(tmp_path)

    with pytest.raises(ValueError):
        pipeline.run(issues="", dry_run=True)


def test_run_dry_run_does_not_process_pdfs(tmp_path, monkeypatch):
    pipeline = make_pipeline(tmp_path)

    def fake_collect(issues, cfg, **kwargs):
        return CollectReport(
            lines=[
                CollectLine(
                    ref=IssueRef("ar", 1990, 17),
                    status="planned",
                    message="Dry run",
                )
            ]
        )

    def unexpected_probe(*args, **kwargs):
        pytest.fail("PDF extraction must not run during dry-run")

    monkeypatch.setattr(module, "collect", fake_collect)
    monkeypatch.setattr(module, "probe_pdf", unexpected_probe)

    report = pipeline.run(
        issues="1990:17",
        editions=("ar",),
        dry_run=True,
    )

    assert len(report.issues) == 1
    assert report.issues[0].status == "planned"
    assert report.documents_processed == 0


def test_process_issue_classifies_split_enactments(tmp_path, monkeypatch):
    pipeline = make_pipeline(tmp_path)
    pdf_path = tmp_path / "raw" / "A1990017.pdf"
    pdf_path.parent.mkdir(parents=True)
    pdf_path.write_bytes(b"fake pdf")

    fake_pages = [SimpleNamespace(number=1, text="labor law")]

    fake_enactment = SimpleNamespace(
        raw_text="Labor relations regulation",
        title="Labor regulation",
        type_label="Law",
    )

    monkeypatch.setattr(
        module,
        "probe_pdf",
        lambda path: SimpleNamespace(
            ok=True,
            extraction_method="text_layer",
            error="",
        ),
    )
    monkeypatch.setattr(module, "extract_pages", lambda path: fake_pages)
    monkeypatch.setattr(
        module,
        "split_gazette",
        lambda pages, lang: [fake_enactment],
    )

    report = CollectionPipelineReportForTest()
    issue_result = SimpleNamespace(
        extraction_method=None,
        enactments_count=0,
        relevant_count=0,
    )

    pipeline._process_issue(
        issue=IssueRef("ar", 1990, 17),
        pdf_path=pdf_path,
        source_document_id=10,
        issue_result=issue_result,
        report=report,
    )

    assert issue_result.enactments_count == 1
    assert issue_result.relevant_count == 1
    assert len(report.enactments) == 1


def test_run_api_dry_run_and_unknown_source(tmp_path, monkeypatch):
    """Verify run_api plans dry-run issues and rejects unknown source names."""
    pipeline = make_pipeline(tmp_path)
    pipeline.source_config = SimpleNamespace(name="JORADP")

    def fake_collect(issues, cfg, **kwargs):
        return CollectReport(
            lines=[CollectLine(ref=ref, status="planned", message="dry") for ref in issues]
        )

    monkeypatch.setattr(module, "collect", fake_collect)
    res = pipeline.run_api(source="joradp", dry_run=True, issues="1990:17,1997:3")
    assert res == {"status": "dry_run", "source": "JORADP", "documents_processed": 2}

    with pytest.raises(ValueError, match="unknown collection source"):
        pipeline.run_api(source="other-site", dry_run=True)


def test_flag_boundary_persists_to_boundary_review(tmp_path, monkeypatch):
    """Unstructured gazette issues (0 enactments) create an open boundary_review item."""
    from app.common.migrate import db_init
    from app.f2_structure.review_queue import ReviewQueue

    pipeline = make_pipeline(tmp_path)
    db_init(pipeline.db_path)
    pdf_path = tmp_path / "raw" / "F1990017.pdf"
    pdf_path.parent.mkdir(parents=True)
    pdf_path.write_bytes(b"fake pdf")

    monkeypatch.setattr(
        module,
        "probe_pdf",
        lambda path: SimpleNamespace(ok=True, extraction_method="text_layer", error=""),
    )
    monkeypatch.setattr(
        module,
        "extract_pages",
        lambda path: [SimpleNamespace(number=1, text="Unstructured appendix without headings.")],
    )
    monkeypatch.setattr(module, "split_gazette", lambda pages, lang: [])

    report = CollectionPipelineReportForTest()
    issue_result = SimpleNamespace(extraction_method=None, enactments_count=0, relevant_count=0)
    pipeline._process_issue(
        issue=IssueRef("fr", 1990, 17),
        pdf_path=pdf_path,
        source_document_id=None,
        issue_result=issue_result,
        report=report,
    )
    items = ReviewQueue(pipeline.db_path).list_items(kind="boundary", status="open")
    assert len(items) == 1
    assert "F1990017.pdf" in items[0].summary


class CollectionPipelineReportForTest:
    def __init__(self):
        self.enactments = []


def test_process_issue_persist_writes_legal_text_and_articles(tmp_path, monkeypatch):
    """When persist=True, relevant enactments are segmented and persisted into legal_text."""
    from contextlib import closing

    from app.common.db import connect
    from app.common.migrate import db_init
    from app.common.repository import insert_source_document
    from app.f1_collect.issue_splitter import LegalEnactment

    pipeline = make_pipeline(tmp_path)
    db_init(pipeline.db_path)
    with closing(connect(pipeline.db_path)) as conn:
        with conn:
            src_doc_id = insert_source_document(
                conn,
                source_id=None,
                kind="jo_issue",
                title="JO 2022 n° 49",
                language="fr",
                url="https://www.joradp.dz/FTP/JO-FRANCAIS/2022/F2022049.pdf",
                local_path="data/raw/F2022049.pdf",
                sha256="a" * 64,
                extraction_method="text_layer",
                page_count=12,
                jo_year=2022,
                jo_number="49",
            )

    pdf_path = tmp_path / "raw" / "F2022049.pdf"
    pdf_path.parent.mkdir(parents=True)
    pdf_path.write_bytes(b"fake pdf")

    enactment = LegalEnactment(
        doc_id="01_22-16",
        type_code="law",
        type_label="Loi",
        number="22-16",
        title="Loi n° 22-16 du 20 juillet 2022 labor test",
        date_signed="2022-07-20",
        start_page=10,
        end_page=11,
        raw_text=(
            "Loi n° 22-16 du 20 juillet 2022 labor test\n"
            "Art. 1er. — Labor law provision one.\n"
            "Art. 2. — Labor law provision two.\n"
            "Fait à Alger, le 20 juillet 2022.\n"
        ),
    )

    monkeypatch.setattr(
        module,
        "probe_pdf",
        lambda path: SimpleNamespace(ok=True, extraction_method="text_layer", error=""),
    )
    monkeypatch.setattr(
        module, "extract_pages", lambda path: [SimpleNamespace(number=10, text=enactment.raw_text)]
    )
    monkeypatch.setattr(module, "split_gazette_full", lambda pages, lang: [enactment])

    report = CollectionPipelineReportForTest()
    issue_result = SimpleNamespace(
        extraction_method=None, enactments_count=0, relevant_count=0, persisted_count=0
    )
    pipeline._process_issue(
        issue=IssueRef("fr", 2022, 49),
        pdf_path=pdf_path,
        source_document_id=src_doc_id,
        issue_result=issue_result,
        report=report,
        persist=True,
    )

    assert issue_result.relevant_count == 1
    assert issue_result.persisted_count == 1
    with closing(connect(pipeline.db_path)) as conn:
        row = conn.execute(
            "SELECT ref_key, kind, norm_rank, jo_number, date_signed, source_document_id "
            "FROM legal_text WHERE ref_key = ?",
            ("loi-22-16",),
        ).fetchone()
        assert row is not None
        assert tuple(row) == ("loi-22-16", "loi", 2, "49", "2022-07-20", src_doc_id)
        art_count = conn.execute(
            "SELECT count(*) FROM article a JOIN legal_text lt ON lt.id = a.legal_text_id "
            "WHERE lt.ref_key = ?",
            ("loi-22-16",),
        ).fetchone()[0]
        assert art_count == 2
