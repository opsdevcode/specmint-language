from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from opsdevcode_specmint.governance.requirements import (
    CONTRACT_SCHEMA,
    GovernanceCompileError,
    compile_requirements_document,
    compile_requirements_from_mint_ir,
)
from opsdevcode_specmint.integration.harness import run_integration_test
from opsdevcode_specmint.integration.models import parse_manifest
from opsdevcode_specmint.mint.project import (
    build_lockfile,
    check_lockfile,
    discover_manifest,
    load_manifest,
)
from test_mint_cli import _run

_ROOT = Path(__file__).resolve().parents[1]
_PROJECT = _ROOT / "examples" / "projects" / "opsdevcode-organization-governance"
_INTEGRATION = _ROOT / "examples" / "integrations" / "opsdevcode-governance-requirements"
_MANIFEST = _INTEGRATION / "mint-integration.json"
_SERVER = _INTEGRATION / "implementation" / "reference_server.py"
_IDENTITY = "opsdevcode.governance.requirements"
_VERSION = "0.1.0"


def _load_handler():
    spec = importlib.util.spec_from_file_location("gov_reference_server", _SERVER)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {_SERVER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.handle


def test_compile_security_requirements_only_declares_bools() -> None:
    config = {
        "organization": "acme",
        "selectors": {"repositories": "org:*"},
        "baseline": {
            "pull_request": True,
            "non_fast_forward": True,
            "deletion": True,
            "required_approving_review_count": 0,
            "bypass_actors": {},
        },
        "extensions": {},
        "exceptions": {},
        "security": {
            "two_factor_required": False,
            "secret_scanning": True,
            "push_protection": True,
        },
    }
    document = compile_requirements_document(config)
    assert document["security"] == {
        "push_protection": True,
        "secret_scanning": True,
        "two_factor_required": False,
    }


def test_compile_opsdevcode_org_requirements() -> None:
    config = {
        "organization": "opsdevcode",
        "selectors": {"repositories": "org:*"},
        "baseline": {
            "pull_request": True,
            "non_fast_forward": True,
            "deletion": False,
            "required_approving_review_count": 1,
            "bypass_actors": {},
        },
        "extensions": {},
        "exceptions": {},
    }
    document = compile_requirements_document(config)
    assert document["contract"] == CONTRACT_SCHEMA
    assert document["organization"] == "opsdevcode"
    assert document["selectors"]["repositories"] == "org:*"
    assert document["baseline"]["required_approving_review_count"] == 1
    assert document["exceptions"] == []
    assert "quality" not in json.dumps(document)


def test_exceptions_require_owner_and_expiry() -> None:
    config = {
        "organization": "acme",
        "selectors": {"repositories": "org:*"},
        "baseline": {
            "pull_request": True,
            "non_fast_forward": True,
            "deletion": False,
            "required_approving_review_count": 1,
            "bypass_actors": {},
        },
        "extensions": {},
        "exceptions": {
            "waiver_one": {
                "repository": "acme/sandbox",
                "control": "baseline.pull_request",
                "owner": "platform@acme.com",
                "expires": "2026-12-31",
                "reason": "documented temporary waiver",
            }
        },
    }
    document = compile_requirements_document(config)
    assert len(document["exceptions"]) == 1
    assert document["exceptions"][0]["owner"] == "platform@acme.com"


def test_compile_from_mint_ir_rejects_repo_github_verb() -> None:
    ir_path = (
        _ROOT / "examples" / "projects" / "repository-governance" / "expected" / "mint-ir.json"
    )
    ir = json.loads(ir_path.read_text(encoding="utf-8"))
    with pytest.raises(GovernanceCompileError, match="opsdevcode.governance.requirements"):
        compile_requirements_from_mint_ir(ir)


def test_opsdevcode_project_lock_and_check() -> None:
    manifest = load_manifest(discover_manifest(_PROJECT))
    lock = build_lockfile(manifest)
    (_PROJECT / "mint.lock").write_bytes(lock.canonical_bytes())
    check_lockfile(manifest)
    code, out, err = _run(["check", "--project", str(_PROJECT), "--locked"])
    assert code == 0, err
    assert '"ok": true' in out


def test_governance_integration_conformance_local() -> None:
    artifact_bytes = _SERVER.read_bytes()
    manifest = parse_manifest(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    fixtures = {
        phase: json.loads((_INTEGRATION / "fixtures" / f"{phase}.json").read_text(encoding="utf-8"))
        for phase in ("observe", "plan", "verify", "evidence")
    }
    argv = [__import__("sys").executable, str(_SERVER)]
    report = run_integration_test(
        argv,
        artifact_bytes=artifact_bytes,
        identity=_IDENTITY,
        version=_VERSION,
        fixtures=fixtures,
    )
    assert report["ok"] is True
    assert report["executeRefused"] is True
    assert manifest.identity == _IDENTITY


def test_compiled_requirements_match_opsdevcode_golden() -> None:
    from opsdevcode_specmint.mint.compile import compile_program
    from opsdevcode_specmint.mint.project import load_project_units

    golden = json.loads((_PROJECT / "compiled" / "requirements.json").read_text(encoding="utf-8"))
    manifest = load_manifest(discover_manifest(_PROJECT))
    program = load_project_units(manifest)
    result = compile_program(root=program.root, units=program.units, extensions=program.extensions)
    assert result.ok and result.ir is not None
    ir_document = json.loads(result.ir.canonical_bytes().decode("utf-8"))
    document = compile_requirements_from_mint_ir(ir_document)
    assert document == golden
    parsed_ok = document["contract"] == CONTRACT_SCHEMA
    assert parsed_ok


def test_compile_governance_script(tmp_path: Path) -> None:
    from opsdevcode_specmint.mint.compile import compile_program
    from opsdevcode_specmint.mint.project import load_project_units

    manifest = load_manifest(discover_manifest(_PROJECT))
    program = load_project_units(manifest)
    result = compile_program(root=program.root, units=program.units, extensions=program.extensions)
    assert result.ok and result.ir is not None
    ir_document = json.loads(result.ir.canonical_bytes().decode("utf-8"))
    document = compile_requirements_from_mint_ir(ir_document)
    assert document["contract"] == CONTRACT_SCHEMA
    out = tmp_path / "requirements.json"
    out.write_bytes(
        (
            json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        ).encode()
    )
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["organization"] == "opsdevcode"
    assert hashlib.sha256(out.read_bytes()).hexdigest()
