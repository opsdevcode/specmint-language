from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from opsdevcode_specmint.integration.models import parse_manifest
from opsdevcode_specmint.integration.plugins import PluginResolveFailure, resolve_plugin_argv
from test_mint_cli import _run

_TERRAFORM_MANIFEST = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "community"
    / "infra.terraform.plan"
    / "mint-integration.json"
)
_GITLAB_MANIFEST = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "community"
    / "repo.gitlab.plan"
    / "mint-integration.json"
)
_GITLAB_SERVER = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "community"
    / "repo.gitlab.plan"
    / "implementation"
    / "reference_server.py"
)
_SERVER = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "community"
    / "infra.terraform.plan"
    / "implementation"
    / "reference_server.py"
)


def test_resolve_plugin_argv_prefers_console_script_when_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = parse_manifest(json.loads(_TERRAFORM_MANIFEST.read_text()))
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    script = fake_bin / "mint-integration-terraform"
    script.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(fake_bin))
    argv = resolve_plugin_argv(manifest, module_path=_SERVER)
    assert argv == [str(script)]


def test_resolve_plugin_argv_falls_back_to_module_path() -> None:
    manifest = parse_manifest(json.loads(_TERRAFORM_MANIFEST.read_text()))
    argv = resolve_plugin_argv(manifest, module_path=_SERVER, search_path=("/empty",))
    assert argv == [sys.executable, str(_SERVER)]


def test_resolve_plugin_argv_failure_names_executable_and_hint() -> None:
    manifest = parse_manifest(json.loads(_TERRAFORM_MANIFEST.read_text()))
    with pytest.raises(PluginResolveFailure) as exc_info:
        resolve_plugin_argv(manifest, search_path=("/empty",))
    failure = exc_info.value
    assert failure.executable == "mint-integration-terraform"
    assert "pip install --no-index" in failure.hint
    assert failure.diagnostic_snapshot()["identity"] == "infra.terraform.plan"


def test_resolve_plugin_argv_failure_names_gitlab_executable_and_hint() -> None:
    manifest = parse_manifest(json.loads(_GITLAB_MANIFEST.read_text()))
    with pytest.raises(PluginResolveFailure) as exc_info:
        resolve_plugin_argv(manifest, search_path=("/empty",))
    failure = exc_info.value
    assert failure.executable == "mint-integration-gitlab"
    assert failure.diagnostic_snapshot()["identity"] == "repo.gitlab.plan"


def test_integrations_test_falls_back_to_module_when_plugin_not_on_path(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = tmp_path / "terraform"
    root.mkdir()
    (root / "mint-integration.json").write_bytes(_TERRAFORM_MANIFEST.read_bytes())
    impl = root / "implementation"
    impl.mkdir()
    (impl / "reference_server.py").write_bytes(_SERVER.read_bytes())
    monkeypatch.setenv("PATH", "/empty")
    code, out, err = _run(["integrations", "test", "--local", str(root)])
    assert code == 0, err
    report = json.loads(out)
    assert report["ok"] is True
    assert report["identity"] == "infra.terraform.plan"


def test_integrations_resolve_reports_version_mismatch(tmp_path: Path) -> None:
    project = tmp_path / "demo"
    project.mkdir()
    (project / "main.mint").write_text(
        "\n".join(
            [
                "mint v0",
                "",
                "automation as-local-marker-1 {",
                '  owner "platform@opsdevcode.com"',
                '  intent "offline resolve version diagnostic"',
                "  use local.sandbox.ensure_marker v1alpha1",
                "  sandbox fixture-alpha",
                "  evidence marker.present",
                "  require authorization",
                "  forbid mutation",
                "  status draft",
                "}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (project / "mint.toml").write_text(
        "\n".join(
            [
                'schema = "mint.project/v0"',
                'name = "demo"',
                'edition = "v0"',
                'root = "main.mint"',
                'units = ["main.mint"]',
                "",
                "[[integrations]]",
                'source = "local.sandbox.ensure_marker"',
                'version = "9.9.9"',
                'capabilities = ["local.sandbox.ensure_marker"]',
                'targets = ["local.sandbox"]',
                'phases = ["describe", "evidence", "observe", "plan", "validate", "verify"]',
                "",
            ]
        ),
        encoding="utf-8",
    )
    code, out, err = _run(
        [
            "integrations",
            "resolve",
            "--project",
            str(project),
            "--capability",
            "local.sandbox.ensure_marker",
            "--capability-version",
            "v1alpha1",
            "--target",
            "fixture-alpha",
            "--target-kind",
            "local.sandbox",
            "--phase",
            "plan",
        ]
    )
    assert code == 1
    assert out == ""
    problem = json.loads(err)
    assert problem["code"] == "MINT_INTEGRATION"
    assert "9.9.9" in problem["message"]
    assert "mint integrations update" in problem["message"]
