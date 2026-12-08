"""Offline infra.terraform.plan reference integration. Stdlib only. No network."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_INTEGRATION = "mint.integration/v0"
SCHEMA_PROTOCOL = "mint.protocol/v0"
SCHEMA_RESULT = "mint.protocol.result/v0"
SCHEMA_OBSERVATION = "mint.observation/v0"
SCHEMA_OPERATION = "mint.operation/v0"
SCHEMA_VERIFICATION = "mint.verification/v0"
SCHEMA_EVIDENCE = "mint.evidence/v0"
IDENTITY = "infra.terraform.plan"
VERSION = "0.1.0"
CAPABILITY = "infrastructure.plan"
CAPABILITY_VERSION = "v1alpha1"
SNAPSHOT_SCHEMA = "mint.terraform-plan-snapshot/v0"
TARGET_KIND = "infra.terraform.workspace"
SUPPORTED = ("describe", "evidence", "observe", "plan", "validate", "verify")
EXECUTION_SUPPORT = "fake"
DESIRED_TERRAFORM_VERSION = "1.9.0"
_SECRET_KEYS = frozenset(
    {
        "access_key",
        "api_key",
        "authorization",
        "credential",
        "password",
        "pat",
        "private_key",
        "secret",
        "token",
    }
)
_MAX = 262_144


class ProtocolError(Exception):
    def __init__(self, code: str, message: str, *, kind: str = "invalid") -> None:
        self.code = code
        self.kind = kind
        super().__init__(message)


def _canonical(mapping: Any) -> bytes:
    return (
        json.dumps(mapping, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    ).encode()


def _digest(mapping: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(mapping)).hexdigest()


def _reject_secrets(value: Any) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in _SECRET_KEYS:
                raise ProtocolError("MINT_PERMISSION", f"secret-shaped field {key}", kind="invalid")
            _reject_secrets(item)
    elif isinstance(value, list):
        for item in value:
            _reject_secrets(item)


def artifact_digest() -> str:
    return "sha256:" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def manifest_document() -> dict[str, Any]:
    return {
        "artifact": {"digest": artifact_digest(), "identity": f"{IDENTITY}/{VERSION}"},
        "capabilities": [{"id": CAPABILITY, "version": CAPABILITY_VERSION}],
        "compatibility": {
            "adapterId": "infra.terraform",
            "adapterSchema": "mint.adapter/v0",
            "adapterVersion": CAPABILITY_VERSION,
            "notes": "lossless plan-only mapping; snapshot in, no terraform CLI or cloud I/O",
        },
        "configurationSchemas": [],
        "deprecation": {"deprecated": False, "eligibleRemoval": "", "successor": ""},
        "executionSupport": EXECUTION_SUPPORT,
        "identity": IDENTITY,
        "implementation": {"executable": "mint-integration-terraform", "runtime": "python3.12"},
        "name": "plan",
        "namespace": "infra.terraform",
        "permissions": [],
        "phases": list(SUPPORTED),
        "protocolVersions": [SCHEMA_PROTOCOL],
        "provenance": {"deterministic": True},
        "schema": SCHEMA_INTEGRATION,
        "targetKinds": [TARGET_KIND],
        "version": VERSION,
    }


def _normalize_changes(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    changes: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        address = str(item.get("address", "")).strip()
        actions = item.get("actions")
        if not address or not isinstance(actions, list) or not actions:
            continue
        normalized_actions = sorted(str(action) for action in actions)
        changes.append({"actions": normalized_actions, "address": address})
    changes.sort(key=lambda entry: entry["address"])
    return changes


def _snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    raw = payload.get("snapshot")
    if raw in (None, {}):
        raise ProtocolError(
            "MINT_SNAPSHOT",
            "missing workspace fixture: supply snapshot with workspace.name "
            "and plan.terraformVersion",
        )
    if not isinstance(raw, dict):
        raise ProtocolError("MINT_SNAPSHOT", "snapshot must be an object")
    schema = str(raw.get("schema", SNAPSHOT_SCHEMA))
    if schema != SNAPSHOT_SCHEMA:
        raise ProtocolError("MINT_SNAPSHOT", f"unsupported snapshot schema {schema}")
    workspace = raw.get("workspace")
    if not isinstance(workspace, dict):
        raise ProtocolError(
            "MINT_SNAPSHOT",
            "missing workspace fixture: snapshot.workspace must be an object",
        )
    workspace_name = str(workspace.get("name", "")).strip()
    if not workspace_name:
        raise ProtocolError(
            "MINT_SNAPSHOT",
            "missing workspace fixture: set snapshot.workspace.name",
        )
    plan = raw.get("plan")
    if not isinstance(plan, dict):
        raise ProtocolError(
            "MINT_SNAPSHOT",
            "missing plan fixture: snapshot.plan must be an object",
        )
    terraform_version = str(plan.get("terraformVersion", "")).strip()
    if not terraform_version:
        raise ProtocolError(
            "MINT_SNAPSHOT",
            "missing plan fixture: set snapshot.plan.terraformVersion",
        )
    return {
        "changes": _normalize_changes(plan.get("changes")),
        "source": str(raw.get("source", "")),
        "terraformVersion": terraform_version,
        "workspaceBackend": str(workspace.get("backend", "")),
        "workspaceName": workspace_name,
    }


def _operation(target_id: str, action: str, desired: dict[str, Any]) -> dict[str, Any]:
    operation: dict[str, Any] = {
        "action": action,
        "desired": desired,
        "logicalName": f"terraform/{target_id}/{action}",
        "schema": SCHEMA_OPERATION,
        "status": "planned",
        "targetId": target_id,
    }
    operation["operationId"] = _digest(
        {key: value for key, value in operation.items() if key != "operationId"}
    )
    return operation


def _observation(payload: dict[str, Any]) -> dict[str, Any]:
    target = payload.get("target")
    capability = payload.get("capability")
    if not isinstance(target, dict) or not isinstance(capability, dict):
        raise ProtocolError("MINT_PROTOCOL", "observe requires target and capability")
    snapshot = _snapshot(payload)
    version_drift = snapshot.get("terraformVersion") != DESIRED_TERRAFORM_VERSION
    change_drift = any(
        "create" in change.get("actions", []) for change in snapshot.get("changes", [])
    )
    body: dict[str, Any] = {
        "capability": {
            "id": str(capability.get("id", "")),
            "version": str(capability.get("version", "")),
        },
        "condition": "drift" if version_drift or change_drift else "aligned",
        "schema": SCHEMA_OBSERVATION,
        "snapshot": snapshot,
        "source": snapshot.get("source") or "declared-request",
        "target": {"id": str(target.get("id", "")), "kind": str(target.get("kind", ""))},
    }
    body["digest"] = _digest({key: value for key, value in body.items() if key != "digest"})
    return body


def _plan(payload: dict[str, Any]) -> dict[str, Any]:
    target = payload.get("target")
    if not isinstance(target, dict):
        raise ProtocolError("MINT_PROTOCOL", "plan requires target")
    kind = str(target.get("kind", ""))
    if kind != TARGET_KIND:
        raise ProtocolError(
            "MINT_CAPABILITY", f"unsupported target kind {kind}", kind="unsupported"
        )
    target_id = str(target.get("id", ""))
    snapshot = _snapshot(payload)
    operations: list[dict[str, Any]] = []
    if snapshot.get("terraformVersion") != DESIRED_TERRAFORM_VERSION:
        operations.append(
            _operation(
                target_id,
                "workspace.terraform_version",
                {
                    "terraformVersion": DESIRED_TERRAFORM_VERSION,
                    "workspaceName": snapshot.get("workspaceName", ""),
                },
            )
        )
    for change in snapshot.get("changes", []):
        address = str(change.get("address", ""))
        actions = change.get("actions", [])
        if "create" in actions or "update" in actions:
            operations.append(
                _operation(
                    target_id,
                    "resource.change.review",
                    {"actions": actions, "address": address},
                )
            )
    if not operations:
        operations.append(
            _operation(
                target_id,
                "workspace.plan.ensure",
                {"workspaceName": snapshot.get("workspaceName", "")},
            )
        )
    return {
        "observationDigest": str(payload.get("observationDigest", "")),
        "operations": operations,
        "schema": "mint.integration-plan/v0",
        "snapshot": snapshot,
    }


def _verify(payload: dict[str, Any]) -> dict[str, Any]:
    execution = payload.get("execution")
    satisfied = (
        isinstance(execution, dict)
        and execution.get("status") in {"completed", "noop"}
        and execution.get("complete") is True
    )
    body: dict[str, Any] = {
        "executionResultDigest": str(payload.get("executionResultDigest", "")),
        "intentSatisfied": satisfied,
        "outcome": "satisfied" if satisfied else "unknown",
        "planDigest": str(payload.get("planDigest", "")),
        "schema": SCHEMA_VERIFICATION,
    }
    body["digest"] = _digest({key: value for key, value in body.items() if key != "digest"})
    return body


def _evidence(payload: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {
        "artifactDigest": artifact_digest(),
        "executionResultDigest": str(payload.get("executionResultDigest", "")),
        "integrationIdentity": IDENTITY,
        "manifestDigest": _digest(manifest_document()),
        "observationDigest": str(payload.get("observationDigest", "")),
        "planDigest": str(payload.get("planDigest", "")),
        "realizationDigest": str(payload.get("realizationDigest", "")),
        "schema": SCHEMA_EVIDENCE,
    }
    body["digest"] = _digest({key: value for key, value in body.items() if key != "digest"})
    return body


def _failure(request_id: str, code: str, message: str, kind: str) -> dict[str, Any]:
    return {
        "error": {"code": code, "data": {"kind": kind}, "message": message},
        "id": request_id,
        "jsonrpc": "2.0",
    }


def handle(document: dict[str, Any]) -> dict[str, Any]:
    if set(document) != {"id", "jsonrpc", "method", "params"}:
        return _failure("", "MINT_PROTOCOL", "unknown request fields", "invalid")
    if document.get("jsonrpc") != "2.0":
        return _failure("", "MINT_PROTOCOL", "unsupported protocol version", "unsupported")
    request_id = document.get("id")
    if not isinstance(request_id, str):
        return _failure("", "MINT_PROTOCOL", "request id must be a string", "invalid")
    params = document.get("params")
    if not isinstance(params, dict):
        return _failure(request_id, "MINT_PROTOCOL", "params must be an object", "invalid")
    try:
        _reject_secrets(params)
        method = document.get("method")
        if method == "negotiate":
            if params.get("protocolVersions") != [SCHEMA_PROTOCOL]:
                raise ProtocolError(
                    "MINT_PROTOCOL", "unsupported protocol version", kind="unsupported"
                )
            return {
                "id": request_id,
                "jsonrpc": "2.0",
                "result": {
                    "executionSupport": EXECUTION_SUPPORT,
                    "phases": list(SUPPORTED),
                    "protocol": SCHEMA_PROTOCOL,
                    "schema": SCHEMA_RESULT,
                },
            }
        if method != "phase":
            raise ProtocolError("MINT_PROTOCOL", "unknown method", kind="unknown")
        phase = str(params.get("phase", ""))
        known = {
            "describe",
            "evidence",
            "execute",
            "observe",
            "plan",
            "recover",
            "validate",
            "verify",
        }
        if phase not in known:
            raise ProtocolError("MINT_PHASE", f"unknown phase {phase}", kind="unknown")
        if phase not in SUPPORTED:
            raise ProtocolError(
                "MINT_PHASE",
                f"phase {phase} is not supported by {IDENTITY}",
                kind="unsupported",
            )
        if params.get("protocol") != SCHEMA_PROTOCOL:
            raise ProtocolError("MINT_PROTOCOL", "unsupported protocol version", kind="unsupported")
        payload = params.get("payload")
        if not isinstance(payload, dict):
            raise ProtocolError("MINT_PROTOCOL", "payload must be an object")
        if phase == "describe":
            result_payload: dict[str, Any] = manifest_document()
        elif phase == "validate":
            result_payload = {"ok": payload == {}, "schema": SCHEMA_RESULT}
        elif phase == "observe":
            result_payload = _observation(payload)
        elif phase == "plan":
            result_payload = _plan(payload)
        elif phase == "verify":
            result_payload = _verify(payload)
        else:
            result_payload = _evidence(payload)
        return {
            "id": request_id,
            "jsonrpc": "2.0",
            "result": {
                "ok": True,
                "payload": result_payload,
                "phase": phase,
                "protocol": SCHEMA_PROTOCOL,
                "schema": SCHEMA_RESULT,
            },
        }
    except ProtocolError as exc:
        return _failure(request_id, exc.code, str(exc), exc.kind)


def serve_stdio() -> int:
    raw = sys.stdin.buffer.readline()
    if not raw or len(raw) > _MAX:
        sys.stdout.buffer.write(
            _canonical(_failure("", "MINT_PROTOCOL", "malformed or oversized request", "invalid"))
        )
        return 1
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        sys.stdout.buffer.write(
            _canonical(_failure("", "MINT_PROTOCOL", "malformed protocol JSON", "invalid"))
        )
        return 1
    if not isinstance(document, dict):
        sys.stdout.buffer.write(
            _canonical(
                _failure("", "MINT_PROTOCOL", "protocol message must be an object", "invalid")
            )
        )
        return 1
    sys.stdout.buffer.write(_canonical(handle(document)))
    return 0


def main() -> int:
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
