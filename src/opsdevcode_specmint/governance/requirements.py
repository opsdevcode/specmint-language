"""Compile opsdevcode.governance.requirements/v1 from Mint IR. Pure; no I/O."""

from __future__ import annotations

from typing import Any

CONTRACT_SCHEMA = "opsdevcode.governance.requirements/v1"
_GOV_VERB = "opsdevcode.governance.requirements"
_ORG_KIND = "github.organization"


class GovernanceCompileError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def compile_requirements_from_mint_ir(document: dict[str, Any]) -> dict[str, Any]:
    if document.get("kind") != "MintIR":
        raise GovernanceCompileError("document kind must be MintIR")
    unit = document.get("unit")
    if not isinstance(unit, dict):
        raise GovernanceCompileError("MintIR unit must be an object")
    verb = unit.get("verb")
    if not isinstance(verb, dict) or verb.get("type") != _GOV_VERB:
        raise GovernanceCompileError(
            f"automation verb must be {_GOV_VERB}; run compile on the governance automation unit"
        )
    targets = unit.get("targets")
    if not isinstance(targets, list) or len(targets) != 1:
        raise GovernanceCompileError(
            "governance automation must apply exactly one organization target"
        )
    target = targets[0]
    if not isinstance(target, dict) or target.get("kind") != _ORG_KIND:
        raise GovernanceCompileError(f"target kind must be {_ORG_KIND}")
    config = target.get("config")
    if not isinstance(config, dict):
        raise GovernanceCompileError("organization target must include config")
    return compile_requirements_document(config)


def compile_requirements_document(config: dict[str, Any]) -> dict[str, Any]:
    organization = config.get("organization")
    if not isinstance(organization, str) or not organization.strip():
        raise GovernanceCompileError("set config organization to a non-empty string")

    selectors = _object_field(config, "selectors", "selectors")
    baseline = _baseline(config.get("baseline"))
    extensions = _object_field(config, "extensions", "extensions")
    exceptions = _exceptions(config.get("exceptions"))
    security = _security(config.get("security"))

    body: dict[str, Any] = {
        "baseline": baseline,
        "contract": CONTRACT_SCHEMA,
        "exceptions": exceptions,
        "extensions": extensions,
        "organization": organization,
        "selectors": selectors,
        "title": f"{organization} organization governance requirements",
    }
    if security is not None:
        body["security"] = security
    return _sort_object(body)


def _object_field(config: dict[str, Any], key: str, label: str) -> dict[str, Any]:
    raw = config.get(key, {})
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise GovernanceCompileError(f"config {label} must be an object")
    return _sort_object(raw)


_SECURITY_KEYS = ("two_factor_required", "secret_scanning", "push_protection")


def _security(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise GovernanceCompileError("config security must be an object when present")
    if not raw:
        return {}
    parsed: dict[str, Any] = {}
    for key in _SECURITY_KEYS:
        if key not in raw:
            continue
        parsed[key] = _bool_field(raw, key)
    unknown = sorted(key for key in raw if key not in _SECURITY_KEYS)
    if unknown:
        joined = ", ".join(unknown)
        raise GovernanceCompileError(f"config security unknown keys: {joined}")
    return _sort_object(parsed) if parsed else {}


def _baseline(raw: Any) -> dict[str, Any]:
    if raw is None:
        raise GovernanceCompileError(
            "config baseline must declare structural branch protection controls"
        )
    if not isinstance(raw, dict):
        raise GovernanceCompileError("config baseline must be an object")
    required = (
        "pull_request",
        "non_fast_forward",
        "deletion",
        "required_approving_review_count",
        "bypass_actors",
    )
    missing = [key for key in required if key not in raw]
    if missing:
        joined = ", ".join(missing)
        raise GovernanceCompileError(f"config baseline must include {joined}")
    bypass = _bypass_actors(raw.get("bypass_actors"))
    baseline: dict[str, Any] = {
        "bypass_actors": bypass,
        "deletion": _bool_field(raw, "deletion"),
        "non_fast_forward": _bool_field(raw, "non_fast_forward"),
        "pull_request": _bool_field(raw, "pull_request"),
        "required_approving_review_count": _int_field(raw, "required_approving_review_count"),
    }
    return baseline


def _bool_field(raw: dict[str, Any], key: str) -> bool:
    value = raw.get(key)
    if not isinstance(value, bool):
        raise GovernanceCompileError(f"config baseline {key} must be true or false")
    return value


def _int_field(raw: dict[str, Any], key: str) -> int:
    value = raw.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise GovernanceCompileError(f"config baseline {key} must be an integer")
    return value


def _bypass_actors(raw: Any) -> list[Any]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return list(raw)
    if isinstance(raw, dict):
        if not raw:
            return []
        actors: list[Any] = []
        for key in sorted(raw):
            entry = raw[key]
            if isinstance(entry, dict):
                actors.append(_sort_object(entry))
            else:
                actors.append(entry)
        return actors
    raise GovernanceCompileError("config baseline bypass_actors must be an object or list")


def _exceptions(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, dict):
        raise GovernanceCompileError(
            "config exceptions must be an object of named exception entries"
        )
    items: list[dict[str, Any]] = []
    for name in sorted(raw):
        entry = raw[name]
        if not isinstance(entry, dict):
            raise GovernanceCompileError(f"exception {name} must be an object")
        parsed = _parse_exception(name, entry)
        items.append(parsed)
    return items


def _parse_exception(name: str, entry: dict[str, Any]) -> dict[str, Any]:
    required = ("repository", "control", "owner", "expires", "reason")
    missing = [key for key in required if key not in entry]
    if missing:
        joined = ", ".join(missing)
        raise GovernanceCompileError(f"exception {name} must include {joined}")
    for key in required:
        value = entry.get(key)
        if not isinstance(value, str) or not value.strip():
            raise GovernanceCompileError(f"exception {name} field {key} must be a non-empty string")
    return {
        "control": str(entry["control"]),
        "expires": str(entry["expires"]),
        "owner": str(entry["owner"]),
        "reason": str(entry["reason"]),
        "repository": str(entry["repository"]),
    }


def _sort_object(raw: dict[str, Any]) -> dict[str, Any]:
    return {key: raw[key] for key in sorted(raw)}
