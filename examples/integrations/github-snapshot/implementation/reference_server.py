"""Plan-only repo.github integration pilot. Canonical snapshots in; no GitHub I/O."""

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
SNAPSHOT_SCHEMA = "mint.repository-snapshot/v0"
SNAPSHOT_KIND = "MintRepositorySnapshot"
IDENTITY = "repo.github.plan"
VERSION = "0.1.0"
CAPABILITY_SETTINGS = "repo.settings"
CAPABILITY_BRANCH = "repo.branch_protection"
CAPABILITY_SECURITY = "repo.security"
CAPABILITY_VERSION = "v1alpha1"
SUPPORTED = ("describe", "evidence", "observe", "plan", "validate", "verify")
EXECUTION_SUPPORT = "fake"
STATUS_SATISFIED = "satisfied"
STATUS_CHANGE = "change"
STATUS_UNKNOWN = "unknown"
_STATUS_RANK = {STATUS_SATISFIED: 0, STATUS_CHANGE: 1, STATUS_UNKNOWN: 2}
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
_FORBIDDEN = (
    "://",
    "github.com",
    "api.github",
    "/users/",
    "/home/",
    "\\",
    "ghp_",
    "gho_",
    "github_pat_",
)
_MAX = 262_144
_ALLOWED_SNAPSHOT_KEYS = frozenset(
    {
        "schema",
        "kind",
        "identity",
        "providerKind",
        "settings",
        "rules",
        "security",
        "files",
        "completeness",
        "unknown",
        "unavailable",
        "unsupported",
        "redacted",
        "digest",
    }
)
_COMPLETENESS = frozenset({"complete", "unknown", "unavailable", "unsupported", "redacted"})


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


def _reject_untrusted(value: Any) -> None:
    if isinstance(value, str):
        lowered = value.lower()
        for needle in _FORBIDDEN:
            if needle in lowered:
                raise ProtocolError(
                    "MINT_SNAPSHOT",
                    f"snapshot contains forbidden substring in {value!r}",
                )
    elif isinstance(value, dict):
        for item in value.values():
            _reject_untrusted(item)
    elif isinstance(value, list):
        for item in value:
            _reject_untrusted(item)


def artifact_digest() -> str:
    return "sha256:" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def manifest_document() -> dict[str, Any]:
    return {
        "artifact": {"digest": artifact_digest(), "identity": f"{IDENTITY}/{VERSION}"},
        "capabilities": [
            {"id": CAPABILITY_SETTINGS, "version": CAPABILITY_VERSION},
            {"id": CAPABILITY_BRANCH, "version": CAPABILITY_VERSION},
            {"id": CAPABILITY_SECURITY, "version": CAPABILITY_VERSION},
        ],
        "compatibility": {
            "adapterId": "repo.github",
            "adapterSchema": "mint.adapter/v0",
            "adapterVersion": CAPABILITY_VERSION,
            "notes": "canonical mint.repository-snapshot/v0 handoff; no GitHub I/O",
        },
        "configurationSchemas": [],
        "deprecation": {"deprecated": False, "eligibleRemoval": "", "successor": ""},
        "executionSupport": EXECUTION_SUPPORT,
        "identity": IDENTITY,
        "implementation": {"executable": "mint-integration-github", "runtime": "python3.12"},
        "name": "plan",
        "namespace": "repo.github",
        "permissions": [],
        "phases": list(SUPPORTED),
        "protocolVersions": [SCHEMA_PROTOCOL],
        "provenance": {"deterministic": True},
        "schema": SCHEMA_INTEGRATION,
        "targetKinds": ["repo.github"],
        "version": VERSION,
    }


def _parse_snapshot(raw: Any) -> dict[str, Any]:
    if raw in (None, {}):
        raise ProtocolError("MINT_SNAPSHOT", "snapshot is required for observe and plan")
    if not isinstance(raw, dict):
        raise ProtocolError("MINT_SNAPSHOT", "snapshot must be an object")
    extra = sorted(set(raw) - _ALLOWED_SNAPSHOT_KEYS)
    if extra:
        raise ProtocolError(
            "MINT_SNAPSHOT",
            f"snapshot uses non-canonical fields {extra}; use mint.repository-snapshot/v0",
        )
    if raw.get("schema") != SNAPSHOT_SCHEMA or raw.get("kind") != SNAPSHOT_KIND:
        raise ProtocolError(
            "MINT_SNAPSHOT",
            f"snapshot must be {SNAPSHOT_SCHEMA} / {SNAPSHOT_KIND}",
        )
    if raw.get("providerKind") != "repo.github":
        raise ProtocolError("MINT_SNAPSHOT", "snapshot providerKind must be repo.github")
    _reject_untrusted(raw)
    identity = raw.get("identity")
    if not isinstance(identity, dict) or not identity.get("owner") or not identity.get("name"):
        raise ProtocolError("MINT_SNAPSHOT", "snapshot identity must include owner and name")
    return raw


def _desired(payload: dict[str, Any]) -> dict[str, Any]:
    raw = payload.get("desired")
    if not isinstance(raw, dict):
        raise ProtocolError("MINT_PROTOCOL", "desired policy object is required")
    checks = raw.get("requiredStatusChecks")
    if checks is None:
        checks_list: list[str] = []
    elif not isinstance(checks, list):
        raise ProtocolError("MINT_PROTOCOL", "requiredStatusChecks must be an array")
    else:
        checks_list = [str(item) for item in checks]
    for section in ("settings", "rules", "security"):
        block = raw.get(section, {})
        if block is None:
            block = {}
        if not isinstance(block, dict):
            raise ProtocolError("MINT_PROTOCOL", f"desired.{section} must be an object")
    return {
        "requiredStatusChecks": checks_list,
        "rules": dict(raw.get("rules") or {}),
        "security": dict(raw.get("security") or {}),
        "settings": dict(raw.get("settings") or {}),
    }


def _compare_section(
    desired: dict[str, Any],
    actual: dict[str, Any],
    *,
    completeness: str,
    unknown_keys: frozenset[str],
    unsupported_keys: frozenset[str],
    section: str,
) -> str:
    if not desired:
        return STATUS_SATISFIED
    if completeness in {STATUS_UNKNOWN, "unavailable", "redacted"}:
        return STATUS_UNKNOWN
    if completeness == "unsupported":
        return STATUS_UNKNOWN
    worst = STATUS_SATISFIED
    for key, want in desired.items():
        field = f"{section}.{key}"
        if key in unsupported_keys or field in unsupported_keys:
            return STATUS_UNKNOWN
        if key in unknown_keys or field in unknown_keys:
            return STATUS_UNKNOWN
        if key not in actual:
            worst = STATUS_CHANGE
            continue
        if actual[key] != want:
            worst = STATUS_CHANGE
    return worst


def _compare_checks(
    desired: list[str],
    snapshot: dict[str, Any],
) -> str:
    if not desired:
        return STATUS_SATISFIED
    completeness = str(
        (snapshot.get("completeness") or {}).get("rules", STATUS_UNKNOWN)
    )
    if completeness in {STATUS_UNKNOWN, "unavailable", "redacted", "unsupported"}:
        return STATUS_UNKNOWN
    rules = snapshot.get("rules")
    if not isinstance(rules, dict):
        return STATUS_CHANGE
    actual = rules.get("requiredStatusChecks")
    if not isinstance(actual, list):
        return STATUS_CHANGE
    have = tuple(sorted(str(item) for item in actual))
    want = tuple(sorted(desired))
    return STATUS_SATISFIED if have == want else STATUS_CHANGE


def _statuses(desired: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, str]:
    completeness = snapshot.get("completeness") if isinstance(snapshot.get("completeness"), dict) else {}
    unknown = frozenset(str(item) for item in (snapshot.get("unknown") or []))
    unsupported = frozenset(str(item) for item in (snapshot.get("unsupported") or []))
    settings = snapshot.get("settings") if isinstance(snapshot.get("settings"), dict) else {}
    rules = snapshot.get("rules") if isinstance(snapshot.get("rules"), dict) else {}
    security = snapshot.get("security") if isinstance(snapshot.get("security"), dict) else {}
    branch_rules = _compare_section(
        desired["rules"],
        rules,
        completeness=str(completeness.get("rules", STATUS_UNKNOWN)),
        unknown_keys=unknown,
        unsupported_keys=unsupported,
        section="rules",
    )
    checks = _compare_checks(desired["requiredStatusChecks"], snapshot)
    branch = branch_rules
    if _STATUS_RANK[checks] > _STATUS_RANK[branch]:
        branch = checks
    return {
        CAPABILITY_SETTINGS: _compare_section(
            desired["settings"],
            settings,
            completeness=str(completeness.get("settings", STATUS_UNKNOWN)),
            unknown_keys=unknown,
            unsupported_keys=unsupported,
            section="settings",
        ),
        CAPABILITY_BRANCH: branch,
        CAPABILITY_SECURITY: _compare_section(
            desired["security"],
            security,
            completeness=str(completeness.get("security", STATUS_UNKNOWN)),
            unknown_keys=unknown,
            unsupported_keys=unsupported,
            section="security",
        ),
    }


def _worse(left: str, right: str) -> str:
    return left if _STATUS_RANK[left] >= _STATUS_RANK[right] else right


def _overall(statuses: dict[str, str]) -> str:
    overall = STATUS_SATISFIED
    for item in statuses.values():
        overall = _worse(overall, item)
    return overall


def _operation(target_id: str, action: str, desired: Any, *, deps: tuple[str, ...] = ()) -> dict[str, Any]:
    operation: dict[str, Any] = {
        "action": action,
        "desired": desired,
        "logicalName": f"policy/{target_id}/{action}",
        "schema": SCHEMA_OPERATION,
        "status": "planned",
        "targetId": target_id,
    }
    if deps:
        operation["dependsOn"] = list(deps)
    operation["operationId"] = _digest(
        {key: value for key, value in operation.items() if key != "operationId"}
    )
    return operation


def _observation(payload: dict[str, Any]) -> dict[str, Any]:
    target = payload.get("target")
    capability = payload.get("capability")
    if not isinstance(target, dict) or not isinstance(capability, dict):
        raise ProtocolError("MINT_PROTOCOL", "observe requires target and capability")
    snapshot = _parse_snapshot(payload.get("snapshot"))
    desired = _desired(payload)
    statuses = _statuses(desired, snapshot)
    overall = _overall(statuses)
    body: dict[str, Any] = {
        "capability": {
            "id": str(capability.get("id", "")),
            "version": str(capability.get("version", "")),
        },
        "condition": overall,
        "schema": SCHEMA_OBSERVATION,
        "source": "supplied-snapshot",
        "statuses": statuses,
        "target": {"id": str(target.get("id", "")), "kind": str(target.get("kind", ""))},
    }
    body["digest"] = _digest({key: value for key, value in body.items() if key != "digest"})
    return body


def _plan(payload: dict[str, Any]) -> dict[str, Any]:
    target = payload.get("target")
    if not isinstance(target, dict):
        raise ProtocolError("MINT_PROTOCOL", "plan requires target")
    if str(target.get("kind", "")) != "repo.github":
        raise ProtocolError(
            "MINT_CAPABILITY",
            f"unsupported target kind {target.get('kind', '')}",
            kind="unsupported",
        )
    snapshot = _parse_snapshot(payload.get("snapshot"))
    desired = _desired(payload)
    statuses = _statuses(desired, snapshot)
    for capability, status in statuses.items():
        if status == STATUS_UNKNOWN:
            raise ProtocolError(
                "MINT_SNAPSHOT",
                f"incomplete snapshot for {capability}; fail closed",
                kind="invalid",
            )
    target_id = str(target.get("id", ""))
    identity = snapshot["identity"]
    owner = str(identity.get("owner", ""))
    name = str(identity.get("name", ""))
    operations: list[dict[str, Any]] = []
    if statuses.get(CAPABILITY_BRANCH) == STATUS_CHANGE:
        rules_op = _operation(
            target_id,
            "rules.ensure",
            desired["rules"],
        )
        operations.append(rules_op)
        if desired["requiredStatusChecks"]:
            operations.append(
                _operation(
                    target_id,
                    "required_checks.ensure",
                    desired["requiredStatusChecks"],
                    deps=(rules_op["operationId"],),
                )
            )
    if statuses.get(CAPABILITY_SETTINGS) == STATUS_CHANGE and desired["settings"]:
        operations.append(
            _operation(
                target_id,
                "settings.update",
                desired["settings"],
            )
        )
    if desired["security"] and statuses.get(CAPABILITY_SECURITY) == STATUS_CHANGE:
        operations.append(
            _operation(
                target_id,
                "security.ensure",
                desired["security"],
            )
        )
    return {
        "identity": {"name": name, "owner": owner},
        "observationDigest": str(payload.get("observationDigest", "")),
        "operations": operations,
        "schema": "mint.integration-plan/v0",
        "statuses": statuses,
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
        "outcome": STATUS_SATISFIED if satisfied else STATUS_UNKNOWN,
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