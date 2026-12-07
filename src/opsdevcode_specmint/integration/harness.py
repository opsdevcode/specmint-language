"""Conformance harness for integration authors. Drives an explicit executable."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from opsdevcode_specmint.integration.canonical import SCHEMA_PROTOCOL
from opsdevcode_specmint.integration.framing import ProtocolError
from opsdevcode_specmint.integration.models import IntegrationManifest, parse_manifest
from opsdevcode_specmint.integration.supervisor import ProcessSupervisor

_FIXTURE_DIR = Path(__file__).with_name("fixtures")
_KIT_PATH = _FIXTURE_DIR / "kit.json"
_PHASES = ("observe", "plan", "verify", "evidence")
KIT_SCHEMA = "mint.integration-conformance-kit/v0"


def load_kit_manifest(*, path: Path | None = None) -> dict[str, Any]:
    source = _KIT_PATH if path is None else path
    if not source.is_file():
        raise ProtocolError(
            "MINT_INTEGRATION",
            f"missing conformance kit manifest {source.name}",
            kind="invalid",
        )
    raw = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ProtocolError(
            "MINT_INTEGRATION",
            "conformance kit manifest must be a JSON object",
            kind="invalid",
        )
    if raw.get("schema") != KIT_SCHEMA:
        raise ProtocolError(
            "MINT_INTEGRATION",
            f"conformance kit schema must be {KIT_SCHEMA}",
            kind="invalid",
        )
    revision = str(raw.get("revision", ""))
    if not revision:
        raise ProtocolError(
            "MINT_INTEGRATION", "conformance kit revision must be set", kind="invalid"
        )
    families = raw.get("families")
    if not isinstance(families, dict) or not families:
        raise ProtocolError(
            "MINT_INTEGRATION",
            "conformance kit families must be a non-empty object",
            kind="invalid",
        )
    return raw


def conformance_kit_revision(*, path: Path | None = None) -> str:
    return str(load_kit_manifest(path=path)["revision"])


def resolve_kit_family(manifest: IntegrationManifest, *, path: Path | None = None) -> str:
    document = load_kit_manifest(path=path)
    families = document["families"]
    if not isinstance(families, dict):
        raise ProtocolError("MINT_INTEGRATION", "conformance kit families must be an object")
    manifest_kinds = frozenset(str(item) for item in manifest.document["targetKinds"])
    manifest_caps = frozenset(
        str(item["id"])
        for item in manifest.document["capabilities"]
        if isinstance(item, dict) and "id" in item
    )
    matched: list[str] = []
    for name, record in families.items():
        if not isinstance(record, dict):
            continue
        kinds = record.get("targetKinds")
        caps = record.get("capabilities")
        if not isinstance(kinds, list) or not kinds:
            continue
        kind_hits = manifest_kinds.intersection(str(item) for item in kinds)
        cap_hits = (
            manifest_caps.intersection(str(item) for item in caps)
            if isinstance(caps, list) and caps
            else frozenset[str]()
        )
        if kind_hits or cap_hits:
            matched.append(str(name))
    if len(matched) == 1:
        return matched[0]
    if len(matched) > 1:
        joined = ", ".join(sorted(matched))
        raise ProtocolError(
            "MINT_INTEGRATION",
            f"ambiguous conformance kit family for {manifest.identity}: {joined}",
            kind="invalid",
        )
    default = str(document.get("defaultFamily", ""))
    if not default:
        raise ProtocolError(
            "MINT_INTEGRATION",
            f"no conformance kit family matches {manifest.identity}",
            kind="invalid",
        )
    return default


def load_kit_fixtures(
    *,
    directory: Path | None = None,
    family: str | None = None,
) -> dict[str, dict[str, Any]]:
    if directory is not None:
        root = directory
    else:
        chosen = family or str(load_kit_manifest().get("defaultFamily", ""))
        if not chosen:
            raise ProtocolError("MINT_INTEGRATION", "conformance kit defaultFamily must be set")
        root = _FIXTURE_DIR / "families" / chosen
    fixtures: dict[str, dict[str, Any]] = {}
    for phase in _PHASES:
        path = root / f"{phase}.json"
        if not path.is_file():
            raise ProtocolError(
                "MINT_INTEGRATION",
                f"missing conformance fixture {phase}.json under {root}",
                kind="invalid",
            )
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ProtocolError(
                "MINT_INTEGRATION",
                f"fixture {phase}.json must be a JSON object",
                kind="invalid",
            )
        fixtures[phase] = raw
    return fixtures


def run_conformance(
    argv: list[str],
    *,
    artifact_bytes: bytes,
    identity: str,
    version: str,
    fixtures: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return run_integration_test(
        argv,
        artifact_bytes=artifact_bytes,
        identity=identity,
        version=version,
        fixtures=fixtures,
    )


def run_integration_test(
    argv: list[str],
    *,
    artifact_bytes: bytes,
    identity: str,
    version: str,
    fixtures: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    digest = "sha256:" + hashlib.sha256(artifact_bytes).hexdigest()
    supervisor = ProcessSupervisor(
        argv,
        identity=identity,
        version=version,
        artifact_digest=digest,
        artifact_bytes=artifact_bytes,
    )
    negotiated = supervisor.negotiate()
    if "error" in negotiated:
        raise ProtocolError("MINT_PROTOCOL", "negotiation failed", kind="unsupported")
    described = supervisor.invoke_phase("describe", {})
    if "error" in described:
        raise ProtocolError("MINT_PROTOCOL", "describe failed")
    manifest = parse_manifest(described["result"]["payload"])
    if manifest.identity != identity or manifest.version != version:
        raise ProtocolError("MINT_INTEGRATION", "describe identity mismatch", kind="invalid")
    if manifest.document["artifact"]["digest"] != digest:
        raise ProtocolError("MINT_DIGEST", "artifact digest mismatch", kind="invalid")
    kit = fixtures
    kit_family = ""
    if kit is None:
        kit_family = resolve_kit_family(manifest)
        kit = load_kit_fixtures(family=kit_family)
    phases: list[str] = ["negotiate", "describe"]
    for phase in _PHASES:
        payload = kit.get(phase, {})
        result = supervisor.invoke_phase(phase, payload)
        if "error" in result:
            raise ProtocolError("MINT_PHASE", f"{phase} failed", kind="invalid")
        body = result["result"]["payload"]
        if not isinstance(body, dict):
            raise ProtocolError("MINT_PROTOCOL", f"{phase} payload must be an object")
        phases.append(phase)
    refused = supervisor.invoke_phase("execute", {})
    error = refused.get("error")
    if not isinstance(error, dict) or error.get("code") != "MINT_PHASE":
        raise ProtocolError("MINT_PHASE", "execute must fail closed", kind="unsupported")
    report: dict[str, Any] = {
        "artifactDigest": digest,
        "conformanceKit": conformance_kit_revision(),
        "executeRefused": True,
        "identity": identity,
        "ok": True,
        "phases": phases,
        "protocol": SCHEMA_PROTOCOL,
        "version": version,
    }
    if kit_family:
        report["conformanceKitFamily"] = kit_family
    return report
