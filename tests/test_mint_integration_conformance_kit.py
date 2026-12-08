"""Shared integration conformance kit and installed GitHub artifact checks."""

from __future__ import annotations

import json
import os
import sys
import zipfile
from pathlib import Path

import pytest

from opsdevcode_specmint.integration.harness import (
    KIT_SCHEMA,
    conformance_kit_revision,
    load_kit_fixtures,
    load_kit_manifest,
    resolve_kit_family,
    run_integration_test,
)
from opsdevcode_specmint.integration.models import parse_manifest
from opsdevcode_specmint.integration.reference_server import IDENTITY, VERSION
from opsdevcode_specmint.mint.github_distribution import verify_recorded_assets
from test_mint_cli import _run

_REPO = Path(__file__).resolve().parents[1]
_SERVER = _REPO / "src" / "opsdevcode_specmint" / "integration" / "reference_server.py"
_ASSETS_ROOT = Path(os.environ.get("MINT_CONFORMANCE_ASSETS_DIR", "/tmp/mint-github-assets"))
_EXPECTED_KIT_REVISION = "mint.integration-conformance-kit/2026.12.07"


def _release_layout(asset_dir: Path, *, tmp_path: Path) -> Path:
    if not asset_dir.is_dir():
        raise FileNotFoundError(asset_dir)
    manifest_path = asset_dir / "mint-integration.json"
    wheels = sorted(asset_dir.glob("*.whl"))
    if not manifest_path.is_file() or not wheels:
        raise FileNotFoundError(asset_dir)
    root = tmp_path / asset_dir.name
    root.mkdir(parents=True, exist_ok=True)
    (root / "mint-integration.json").write_bytes(manifest_path.read_bytes())
    implementation = root / "implementation"
    implementation.mkdir()
    with zipfile.ZipFile(wheels[0]) as archive:
        payload = archive.read("implementation/reference_server.py")
    (implementation / "reference_server.py").write_bytes(payload)
    return root


def test_conformance_kit_revision_is_pinned() -> None:
    manifest = load_kit_manifest()
    assert manifest["schema"] == KIT_SCHEMA
    assert conformance_kit_revision() == _EXPECTED_KIT_REVISION
    for family in (
        "local.sandbox",
        "repo.github",
        "repo.gitlab",
        "repo.jenkins",
        "observability.otel",
        "infra.terraform",
    ):
        fixtures = load_kit_fixtures(family=family)
        assert set(fixtures) == {"observe", "plan", "verify", "evidence"}


def test_resolve_kit_family_for_packaged_and_github_manifests() -> None:
    packaged = parse_manifest(
        json.loads(
            (_REPO / "examples/integrations/local-sandbox/mint-integration.json").read_text()
        )
    )
    assert resolve_kit_family(packaged) == "local.sandbox"
    github_manifest_path = _ASSETS_ROOT / "mint-integration-github/mint-integration.json"
    if not github_manifest_path.is_file():
        pytest.skip(f"missing {github_manifest_path}")
    github_manifest = json.loads(github_manifest_path.read_text())
    assert resolve_kit_family(parse_manifest(github_manifest)) == "repo.github"
    gitlab_fixture = _REPO / "tests/fixtures/community/repo.gitlab.plan/mint-integration.json"
    gitlab_manifest = parse_manifest(json.loads(gitlab_fixture.read_text()))
    assert resolve_kit_family(gitlab_manifest) == "repo.gitlab"
    jenkins_fixture = _REPO / "tests/fixtures/community/repo.jenkins.plan/mint-integration.json"
    jenkins_manifest = parse_manifest(json.loads(jenkins_fixture.read_text()))
    assert resolve_kit_family(jenkins_manifest) == "repo.jenkins"
    otel_manifest_path = (
        _REPO / "tests/fixtures/community/observability.otel.query/mint-integration.json"
    )
    otel_manifest = parse_manifest(json.loads(otel_manifest_path.read_text()))
    assert resolve_kit_family(otel_manifest) == "observability.otel"
    terraform_manifest_path = (
        _REPO / "tests/fixtures/community/infra.terraform.plan/mint-integration.json"
    )
    terraform_manifest = parse_manifest(json.loads(terraform_manifest_path.read_text()))
    assert resolve_kit_family(terraform_manifest) == "infra.terraform"


def test_packaged_reference_report_includes_kit_metadata() -> None:
    report = run_integration_test(
        [sys.executable, str(_SERVER)],
        artifact_bytes=_SERVER.read_bytes(),
        identity=IDENTITY,
        version=VERSION,
    )
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert report["conformanceKit"] == _EXPECTED_KIT_REVISION
    assert report["conformanceKitFamily"] == "local.sandbox"


@pytest.mark.parametrize(
    ("asset_name", "expected_family"),
    [
        ("mint-integration-local", "local.sandbox"),
        ("mint-integration-github", "repo.github"),
        ("mint-integration-gitlab", "repo.gitlab"),
    ],
)
def test_installed_release_artifact_conformance(
    tmp_path: Path, asset_name: str, expected_family: str
) -> None:
    asset_dir = _ASSETS_ROOT / asset_name
    if not asset_dir.is_dir():
        pytest.skip(f"missing release assets under {asset_dir}")
    matches = verify_recorded_assets(asset_dir.parent)
    assert matches and all(item.ok for item in matches), [item.message for item in matches]
    layout = _release_layout(asset_dir, tmp_path=tmp_path)
    manifest = parse_manifest(json.loads((layout / "mint-integration.json").read_text()))
    server = layout / "implementation" / "reference_server.py"
    report = run_integration_test(
        [sys.executable, str(server)],
        artifact_bytes=server.read_bytes(),
        identity=manifest.identity,
        version=manifest.version,
    )
    assert report["ok"] is True
    assert report["conformanceKit"] == _EXPECTED_KIT_REVISION
    assert report["conformanceKitFamily"] == expected_family
    code, out, err = _run(["integrations", "test", "--local", str(layout)])
    assert code == 0, err
    cli_report = json.loads(out)
    assert cli_report["conformanceKit"] == _EXPECTED_KIT_REVISION
    assert cli_report["conformanceKitFamily"] == expected_family


def test_malformed_kit_fixture_fails_closed(tmp_path: Path) -> None:
    broken = tmp_path / "fixtures"
    broken.mkdir()
    (broken / "observe.json").write_text("[]", encoding="utf-8")
    with pytest.raises(Exception, match="JSON object"):
        load_kit_fixtures(directory=broken)
