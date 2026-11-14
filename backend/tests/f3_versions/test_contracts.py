"""Contract tests for F3 version management and amendment parsing stubs."""

from pathlib import Path

import pytest

from app.f3_versions.amendment_parser import parse_amendment_text
from app.f3_versions.version_manager import VersionManager
from tests.contract_utils import assert_params


def test_version_manager_signatures_and_stub_errors(tmp_path: Path) -> None:
    """Verify VersionManager method parameter names and Anas NotImplementedError stubs."""
    assert_params(VersionManager.__init__, ["db_path"])
    assert_params(VersionManager.as_of, ["article_ref", "on"])
    assert_params(VersionManager.list_versions, ["article_ref"])
    assert_params(VersionManager.versions_in_force, ["on", "languages"])
    assert_params(VersionManager.diff, ["from_version_id", "to_version_id"])
    assert_params(VersionManager.apply_relation, ["relation_id"])

    vm = VersionManager(tmp_path / "fake.sqlite")
    assert vm.db_path == tmp_path / "fake.sqlite"

    for call in (
        lambda: vm.as_of("fake-law#1"),
        lambda: vm.list_versions("fake-law#1"),
        lambda: vm.versions_in_force("2025-01-01"),
        lambda: vm.diff(1, 2),
        lambda: vm.apply_relation(1),
    ):
        with pytest.raises(NotImplementedError, match="Anas"):
            call()


def test_amendment_parser_signature_and_stub_error() -> None:
    """Verify parse_amendment_text parameter names and Anas NotImplementedError stub."""
    assert_params(parse_amendment_text, ["text", "target_ref_key", "default_effective_date"])
    with pytest.raises(NotImplementedError, match="Anas"):
        parse_amendment_text("fake text", target_ref_key="fake-law")
