"""Offline plugin executable hints for catalog and manifest records."""

from __future__ import annotations

from typing import Any

from opsdevcode_specmint.mint.catalog import CatalogIntegration

_KNOWN_EXECUTABLES: dict[str, tuple[str, str]] = {
    "infra.terraform.plan": ("mint-integration-terraform", "python3.12"),
    "local.sandbox.ensure_marker": ("mint-integration-local", "python3.12"),
    "observability.otel.query": ("mint-integration-observability-otel", "python3.12"),
    "repo.github.plan": ("mint-integration-github", "python3.12"),
    "repo.gitlab.plan": ("mint-integration-gitlab", "python3.12"),
    "repo.jenkins.plan": ("mint-integration-jenkins", "python3.12"),
}


def plugin_hint_for_identity(identity: str) -> dict[str, str]:
    executable, runtime = _KNOWN_EXECUTABLES.get(
        identity,
        (_executable_from_identity(identity), "python3.12"),
    )
    return {
        "executable": executable,
        "runtime": runtime,
    }


def plugin_hint_from_manifest(document: dict[str, Any]) -> dict[str, str]:
    impl = document.get("implementation")
    if isinstance(impl, dict):
        executable = str(impl.get("executable", "")).strip()
        runtime = str(impl.get("runtime", "")).strip()
        if executable and runtime:
            return {"executable": executable, "runtime": runtime}
    identity = str(document.get("identity", "")).strip()
    return plugin_hint_for_identity(identity)


def plugin_discovery_for_catalog(record: CatalogIntegration) -> dict[str, Any]:
    hint = plugin_hint_for_identity(record.identity)
    payload: dict[str, Any] = {
        "executable": hint["executable"],
        "origin": record.origin,
        "runtime": hint["runtime"],
    }
    if record.github is not None:
        payload["release"] = {
            "artifact": record.github.artifact,
            "repository": record.github.repository,
            "tag": record.github.tag,
        }
    return payload


def _executable_from_identity(identity: str) -> str:
    slug = identity.split(".", 1)[0] if "." in identity else identity
    return f"mint-integration-{slug.replace('.', '-')}"
