from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from opsdevcode_specmint.integration.harness import (
    conformance_kit_revision,
    load_kit_fixtures,
    resolve_kit_family,
    run_integration_test,
)
from opsdevcode_specmint.integration.models import parse_manifest
from opsdevcode_specmint.integration.reference_server import IDENTITY, VERSION, artifact_digest
from opsdevcode_specmint.integration.sdk import (
    handle_protocol_document,
    load_manifest_file,
)
from test_mint_cli import _run

_SERVER = Path(__file__).resolve().parents[1] / "src" / "opsdevcode_specmint" / "integration"
_EXAMPLE = (
    Path(__file__).resolve().parents[1]
    / "examples"
    / "integrations"
    / "local-sandbox"
    / "mint-integration.json"
)
_GITHUB_PLAN_IDENTITY = "repo.github.plan"
_GITHUB_PLAN_VERSION = "0.1.0"
_GITHUB_PLAN_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "community" / "repo.github.plan"
)
_OTEL_QUERY_IDENTITY = "observability.otel.query"
_OTEL_QUERY_VERSION = "0.1.0"
_OTEL_QUERY_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "community" / "observability.otel.query"
)
_TERRAFORM_PLAN_IDENTITY = "infra.terraform.plan"
_TERRAFORM_PLAN_VERSION = "0.1.0"
_TERRAFORM_PLAN_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "community" / "infra.terraform.plan"
)
_GITLAB_PLAN_IDENTITY = "repo.gitlab.plan"
_GITLAB_PLAN_VERSION = "0.1.0"
_GITLAB_PLAN_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "community" / "repo.gitlab.plan"
)
_JENKINS_PLAN_IDENTITY = "repo.jenkins.plan"
_JENKINS_PLAN_VERSION = "0.1.0"
_JENKINS_PLAN_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "community" / "repo.jenkins.plan"
)
_KIT_REVISION = "mint.integration-conformance-kit/2026.12.07"


def _load_community_handler(server_path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, server_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {server_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.handle


def _load_otel_query_handler():
    return _load_community_handler(
        _OTEL_QUERY_FIXTURE / "implementation" / "reference_server.py",
        "otel_query_reference_server",
    )


def _load_terraform_plan_handler():
    return _load_community_handler(
        _TERRAFORM_PLAN_FIXTURE / "implementation" / "reference_server.py",
        "terraform_plan_reference_server",
    )


def _load_gitlab_plan_handler():
    return _load_community_handler(
        _GITLAB_PLAN_FIXTURE / "implementation" / "reference_server.py",
        "gitlab_plan_reference_server",
    )


def test_load_manifest_file_round_trip() -> None:
    manifest = load_manifest_file(_EXAMPLE)
    assert manifest.identity == IDENTITY
    assert "execute" not in manifest.phases
    assert manifest.execution_support == "fake"


def test_handle_protocol_observe_and_execute_refused() -> None:
    observed = handle_protocol_document(
        {
            "id": "observe",
            "jsonrpc": "2.0",
            "method": "phase",
            "params": {
                "integration": {"identity": IDENTITY, "version": VERSION},
                "payload": {
                    "capability": {"id": IDENTITY, "version": "v1alpha1"},
                    "target": {"id": "fixture-alpha", "kind": "local.sandbox"},
                },
                "phase": "observe",
                "protocol": "mint.protocol/v0",
                "schema": "mint.protocol.request/v0",
            },
        }
    )
    assert observed["result"]["ok"] is True
    assert observed["result"]["payload"]["schema"] == "mint.observation/v0"
    refused = handle_protocol_document(
        {
            "id": "execute",
            "jsonrpc": "2.0",
            "method": "phase",
            "params": {
                "integration": {"identity": IDENTITY, "version": VERSION},
                "payload": {},
                "phase": "execute",
                "protocol": "mint.protocol/v0",
                "schema": "mint.protocol.request/v0",
            },
        }
    )
    assert refused["error"]["code"] == "MINT_PHASE"


def test_unknown_protocol_field_fails_closed() -> None:
    result = handle_protocol_document(
        {
            "extra": True,
            "id": "n",
            "jsonrpc": "2.0",
            "method": "negotiate",
            "params": {},
        }
    )
    assert result["error"]["code"] == "MINT_PROTOCOL"


def test_integrations_test_cli_runs_kit() -> None:
    import sys

    report = run_integration_test(
        [sys.executable, str(_SERVER / "reference_server.py")],
        artifact_bytes=(_SERVER / "reference_server.py").read_bytes(),
        identity=IDENTITY,
        version=VERSION,
    )
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert report["phases"] == [
        "negotiate",
        "describe",
        "observe",
        "plan",
        "verify",
        "evidence",
    ]
    assert report["artifactDigest"] == artifact_digest()
    assert report["conformanceKit"] == conformance_kit_revision() == _KIT_REVISION
    assert report["conformanceKitFamily"] == "local.sandbox"
    code, out, err = _run(["integrations", "test", IDENTITY])
    assert code == 0, err
    body = json.loads(out)
    assert body["ok"] is True
    assert body["executeRefused"] is True
    alias, alias_out, alias_err = _run(["integrations", "conformance", IDENTITY])
    assert alias == 0, alias_err
    assert json.loads(alias_out)["phases"] == body["phases"]


def test_integrations_test_default_identity() -> None:
    code, out, err = _run(["integrations", "test"])
    assert code == 0, err
    body = json.loads(out)
    assert body["identity"] == IDENTITY
    assert "apply" not in _run([])[1].split()


def test_repo_github_plan_community_conformance_contract() -> None:
    """Offline contract check for the catalog ``repo.github.plan`` integration.

    Reproduce locally from the repo root (no network, no Release download)::

        PYTHONPATH=src pytest tests/test_mint_integration_sdk.py \\
          -k test_repo_github_plan_community_conformance_contract -q

    The fixture tree is ``tests/fixtures/community/repo.github.plan/`` (manifest +
    ``implementation/reference_server.py``). CI uses the same ``run_integration_test``
    harness against downloaded GitHub Release assets under ``/tmp/mint-github-assets``.
    """
    import sys

    manifest_path = _GITHUB_PLAN_FIXTURE / "mint-integration.json"
    server = _GITHUB_PLAN_FIXTURE / "implementation" / "reference_server.py"
    manifest = parse_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    assert manifest.identity == _GITHUB_PLAN_IDENTITY
    assert manifest.version == _GITHUB_PLAN_VERSION
    assert resolve_kit_family(manifest) == "repo.github"
    kit = load_kit_fixtures(family="repo.github")
    assert kit["observe"]["snapshot"]["schema"] == "mint.repository-snapshot/v0"
    assert kit["observe"]["capability"]["id"] == "repo.settings"
    report = run_integration_test(
        [sys.executable, str(server)],
        artifact_bytes=server.read_bytes(),
        identity=manifest.identity,
        version=manifest.version,
    )
    assert kit["plan"]["target"]["kind"] == "repo.github"
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert report["identity"] == _GITHUB_PLAN_IDENTITY
    assert report["conformanceKit"] == _KIT_REVISION
    assert report["conformanceKitFamily"] == "repo.github"
    assert report["phases"] == [
        "negotiate",
        "describe",
        "observe",
        "plan",
        "verify",
        "evidence",
    ]
    code, out, err = _run(["integrations", "test", "--local", str(_GITHUB_PLAN_FIXTURE)])
    assert code == 0, err
    cli_report = json.loads(out)
    assert cli_report["conformanceKitFamily"] == "repo.github"


def test_observability_otel_query_community_conformance_contract() -> None:
    """Offline contract check for ``observability.otel.query``.

    Reproduce locally from the repo root (no network)::

        PYTHONPATH=src pytest tests/test_mint_integration_sdk.py \\
          -k test_observability_otel_query_community_conformance_contract -q

    Fixture tree: ``tests/fixtures/community/observability.otel.query/``.
    """
    import sys

    manifest_path = _OTEL_QUERY_FIXTURE / "mint-integration.json"
    server = _OTEL_QUERY_FIXTURE / "implementation" / "reference_server.py"
    manifest = parse_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    assert manifest.identity == _OTEL_QUERY_IDENTITY
    assert manifest.version == _OTEL_QUERY_VERSION
    assert resolve_kit_family(manifest) == "observability.otel"
    kit = load_kit_fixtures(family="observability.otel")
    assert kit["observe"]["snapshot"]["schema"] == "mint.observability-otel-snapshot/v0"
    assert kit["observe"]["capability"]["id"] == "observability.metrics.query"
    report = run_integration_test(
        [sys.executable, str(server)],
        artifact_bytes=server.read_bytes(),
        identity=manifest.identity,
        version=manifest.version,
    )
    assert kit["plan"]["target"]["kind"] == "observability.otel.endpoint"
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert report["identity"] == _OTEL_QUERY_IDENTITY
    assert report["conformanceKit"] == _KIT_REVISION
    assert report["conformanceKitFamily"] == "observability.otel"
    assert report["phases"] == [
        "negotiate",
        "describe",
        "observe",
        "plan",
        "verify",
        "evidence",
    ]
    code, out, err = _run(["integrations", "test", "--local", str(_OTEL_QUERY_FIXTURE)])
    assert code == 0, err
    cli_report = json.loads(out)
    assert cli_report["conformanceKitFamily"] == "observability.otel"


def test_observability_otel_query_missing_endpoint_fixture_fails_closed() -> None:
    manifest_path = _OTEL_QUERY_FIXTURE / "mint-integration.json"
    manifest = parse_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    assert manifest.execution_support == "fake"
    otel_handle = _load_otel_query_handler()

    missing_endpoint = handle_protocol_document(
        {
            "id": "observe-missing-endpoint",
            "jsonrpc": "2.0",
            "method": "phase",
            "params": {
                "integration": {
                    "identity": _OTEL_QUERY_IDENTITY,
                    "version": _OTEL_QUERY_VERSION,
                },
                "payload": {
                    "capability": {"id": "observability.metrics.query", "version": "v1alpha1"},
                    "snapshot": {"schema": "mint.observability-otel-snapshot/v0"},
                    "target": {"id": "metrics-primary", "kind": "observability.otel.endpoint"},
                },
                "phase": "observe",
                "protocol": "mint.protocol/v0",
                "schema": "mint.protocol.request/v0",
            },
        },
        handler=otel_handle,
    )
    assert missing_endpoint["error"]["code"] == "MINT_SNAPSHOT"
    assert "endpoint" in missing_endpoint["error"]["message"]

    refused_execute = handle_protocol_document(
        {
            "id": "execute",
            "jsonrpc": "2.0",
            "method": "phase",
            "params": {
                "integration": {
                    "identity": _OTEL_QUERY_IDENTITY,
                    "version": _OTEL_QUERY_VERSION,
                },
                "payload": {},
                "phase": "execute",
                "protocol": "mint.protocol/v0",
                "schema": "mint.protocol.request/v0",
            },
        },
        handler=otel_handle,
    )
    assert refused_execute["error"]["code"] == "MINT_PHASE"


def test_infra_terraform_plan_community_conformance_contract() -> None:
    """Offline contract check for ``infra.terraform.plan``.

    Reproduce locally from the repo root (no network)::

        PYTHONPATH=src pytest tests/test_mint_integration_sdk.py \\
          -k test_infra_terraform_plan_community_conformance_contract -q

    Fixture tree: ``tests/fixtures/community/infra.terraform.plan/``.
    """
    import sys

    manifest_path = _TERRAFORM_PLAN_FIXTURE / "mint-integration.json"
    server = _TERRAFORM_PLAN_FIXTURE / "implementation" / "reference_server.py"
    manifest = parse_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    assert manifest.identity == _TERRAFORM_PLAN_IDENTITY
    assert manifest.version == _TERRAFORM_PLAN_VERSION
    assert resolve_kit_family(manifest) == "infra.terraform"
    kit = load_kit_fixtures(family="infra.terraform")
    assert kit["observe"]["snapshot"]["schema"] == "mint.terraform-plan-snapshot/v0"
    assert kit["observe"]["capability"]["id"] == "infrastructure.plan"
    report = run_integration_test(
        [sys.executable, str(server)],
        artifact_bytes=server.read_bytes(),
        identity=manifest.identity,
        version=manifest.version,
    )
    assert kit["plan"]["target"]["kind"] == "infra.terraform.workspace"
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert report["identity"] == _TERRAFORM_PLAN_IDENTITY
    assert report["conformanceKit"] == _KIT_REVISION
    assert report["conformanceKitFamily"] == "infra.terraform"
    assert report["phases"] == [
        "negotiate",
        "describe",
        "observe",
        "plan",
        "verify",
        "evidence",
    ]
    code, out, err = _run(["integrations", "test", "--local", str(_TERRAFORM_PLAN_FIXTURE)])
    assert code == 0, err
    cli_report = json.loads(out)
    assert cli_report["conformanceKitFamily"] == "infra.terraform"


def test_infra_terraform_plan_missing_workspace_fixture_fails_closed() -> None:
    manifest_path = _TERRAFORM_PLAN_FIXTURE / "mint-integration.json"
    manifest = parse_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    assert manifest.execution_support == "fake"
    terraform_handle = _load_terraform_plan_handler()

    missing_workspace = handle_protocol_document(
        {
            "id": "observe-missing-workspace",
            "jsonrpc": "2.0",
            "method": "phase",
            "params": {
                "integration": {
                    "identity": _TERRAFORM_PLAN_IDENTITY,
                    "version": _TERRAFORM_PLAN_VERSION,
                },
                "payload": {
                    "capability": {"id": "infrastructure.plan", "version": "v1alpha1"},
                    "snapshot": {"schema": "mint.terraform-plan-snapshot/v0"},
                    "target": {"id": "prod-network", "kind": "infra.terraform.workspace"},
                },
                "phase": "observe",
                "protocol": "mint.protocol/v0",
                "schema": "mint.protocol.request/v0",
            },
        },
        handler=terraform_handle,
    )
    assert missing_workspace["error"]["code"] == "MINT_SNAPSHOT"
    assert "workspace" in missing_workspace["error"]["message"]


def test_repo_gitlab_plan_community_conformance_contract() -> None:
    import sys

    manifest_path = _GITLAB_PLAN_FIXTURE / "mint-integration.json"
    server = _GITLAB_PLAN_FIXTURE / "implementation" / "reference_server.py"
    manifest = parse_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    assert manifest.identity == _GITLAB_PLAN_IDENTITY
    assert manifest.version == _GITLAB_PLAN_VERSION
    assert resolve_kit_family(manifest) == "repo.gitlab"
    kit = load_kit_fixtures(family="repo.gitlab")
    assert kit["observe"]["capability"]["id"] == "repo.gitlab.plan"
    report = run_integration_test(
        [sys.executable, str(server)],
        artifact_bytes=server.read_bytes(),
        identity=manifest.identity,
        version=manifest.version,
    )
    assert kit["plan"]["target"]["kind"] == "repo.gitlab"
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert report["conformanceKitFamily"] == "repo.gitlab"
    code, out, err = _run(["integrations", "test", "--local", str(_GITLAB_PLAN_FIXTURE)])
    assert code == 0, err
    cli_report = json.loads(out)
    assert cli_report["conformanceKitFamily"] == "repo.gitlab"


def test_repo_jenkins_plan_community_conformance_contract() -> None:
    import sys

    manifest_path = _JENKINS_PLAN_FIXTURE / "mint-integration.json"
    server = _JENKINS_PLAN_FIXTURE / "implementation" / "reference_server.py"
    manifest = parse_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    assert manifest.identity == _JENKINS_PLAN_IDENTITY
    assert manifest.version == _JENKINS_PLAN_VERSION
    assert resolve_kit_family(manifest) == "repo.jenkins"
    kit = load_kit_fixtures(family="repo.jenkins")
    assert kit["observe"]["capability"]["id"] == "repo.jenkins.plan"
    report = run_integration_test(
        [sys.executable, str(server)],
        artifact_bytes=server.read_bytes(),
        identity=manifest.identity,
        version=manifest.version,
    )
    assert kit["plan"]["target"]["kind"] == "repo.jenkins"
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert report["conformanceKitFamily"] == "repo.jenkins"
    code, out, err = _run(["integrations", "test", "--local", str(_JENKINS_PLAN_FIXTURE)])
    assert code == 0, err
    cli_report = json.loads(out)
    assert cli_report["conformanceKitFamily"] == "repo.jenkins"
