"""Deterministic capability-to-integration realization. Fail closed."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from opsdevcode_specmint.integration.models import IntegrationManifest, realization_document
from opsdevcode_specmint.integration.plugin_discovery import plugin_hint_for_identity


@dataclass(frozen=True, slots=True)
class IntegrationRequirement:
    source: str
    version: str
    local: str
    capabilities: tuple[str, ...]
    targets: tuple[str, ...]
    phases: tuple[str, ...]
    realization: str


@dataclass(frozen=True, slots=True)
class ResolutionFailure(Exception):
    code: str
    message: str
    kind: str
    snapshot: dict[str, Any] = field(default_factory=dict)


def select(
    requirements: tuple[IntegrationRequirement, ...],
    manifests: tuple[IntegrationManifest, ...],
    *,
    capability_id: str,
    capability_version: str,
    target_id: str,
    target_kind: str,
    phase: str,
) -> dict[str, object]:
    indexed = {item.identity: item for item in manifests}
    if len(indexed) != len(manifests):
        raise ResolutionFailure("MINT_INTEGRATION", "duplicate integration identity", "invalid")
    matches: list[IntegrationManifest] = []
    explicit = ""
    for requirement in requirements:
        manifest = indexed.get(requirement.source)
        if manifest is None:
            raise ResolutionFailure(
                "MINT_INTEGRATION",
                f"missing integration {requirement.source}",
                "unavailable",
            )
        if requirement.version != manifest.version:
            raise ResolutionFailure(
                "MINT_INTEGRATION",
                (
                    f"integration {requirement.source} version {requirement.version} does not "
                    f"match manifest {manifest.version}; set [[integrations]].version in "
                    "mint.toml or run mint integrations update"
                ),
                "invalid",
                snapshot={
                    "capability": {
                        "id": capability_id,
                        "version": capability_version,
                    },
                    "integration": requirement.source,
                    "manifestVersion": manifest.version,
                    "phase": phase,
                    "plugin": plugin_hint_for_identity(requirement.source),
                    "pinnedVersion": requirement.version,
                    "target": {"id": target_id, "kind": target_kind},
                },
            )
        if "mint.protocol/v0" not in manifest.document["protocolVersions"]:
            raise ResolutionFailure(
                "MINT_PROTOCOL",
                f"unsupported protocol for {requirement.source}",
                "unsupported",
            )
        capability_ok = any(
            item["id"] == capability_id and item["version"] == capability_version
            for item in manifest.document["capabilities"]
        )
        if capability_id not in requirement.capabilities or not capability_ok:
            continue
        kinds = manifest.document["targetKinds"]
        if target_kind not in requirement.targets or target_kind not in kinds:
            continue
        if phase not in requirement.phases or phase not in manifest.phases:
            continue
        if requirement.realization and requirement.realization != manifest.identity:
            raise ResolutionFailure(
                "MINT_REALIZATION",
                f"explicit realization {requirement.realization} != {manifest.identity}",
                "invalid",
            )
        explicit = requirement.realization or explicit
        matches.append(manifest)
    if explicit:
        matches = [item for item in matches if item.identity == explicit]
    if not matches:
        raise ResolutionFailure(
            "MINT_REALIZATION",
            f"no integration realizes {capability_id} for {target_kind} phase {phase}",
            "unavailable",
            snapshot=_resolution_snapshot(
                requirements,
                capability_id=capability_id,
                capability_version=capability_version,
                target_id=target_id,
                target_kind=target_kind,
                phase=phase,
            ),
        )
    if len(matches) > 1:
        names = ", ".join(sorted(item.identity for item in matches))
        raise ResolutionFailure(
            "MINT_REALIZATION",
            f"ambiguous integrations {names} for {capability_id}",
            "ambiguous",
        )
    chosen = matches[0]
    if capability_version not in {
        item["version"] for item in chosen.document["capabilities"] if item["id"] == capability_id
    }:
        raise ResolutionFailure(
            "MINT_CAPABILITY",
            f"unsupported capability version {capability_version}",
            "unsupported",
        )
    return realization_document(
        capability_id=capability_id,
        capability_version=capability_version,
        target_id=target_id,
        target_kind=target_kind,
        manifest=chosen,
    )


def _resolution_snapshot(
    requirements: tuple[IntegrationRequirement, ...],
    *,
    capability_id: str,
    capability_version: str,
    target_id: str,
    target_kind: str,
    phase: str,
) -> dict[str, Any]:
    from opsdevcode_specmint.mint.catalog import catalog_integration, search_catalog_integrations

    catalog_candidates = [
        item.identity
        for item in search_catalog_integrations(
            capability=capability_id,
            target_kind_filter=target_kind,
        )
    ]
    pinned = [
        {
            "capabilities": list(requirement.capabilities),
            "phases": list(requirement.phases),
            "plugin": plugin_hint_for_identity(requirement.source),
            "source": requirement.source,
            "targets": list(requirement.targets),
            "version": requirement.version,
        }
        for requirement in requirements
    ]
    hints: list[dict[str, Any]] = []
    for identity in catalog_candidates[:6]:
        record = catalog_integration(identity)
        entry: dict[str, Any] = {
            "identity": identity,
            "plugin": plugin_hint_for_identity(identity),
        }
        if record is not None:
            entry["origin"] = record.origin
        hints.append(entry)
    snapshot: dict[str, Any] = {
        "capability": {"id": capability_id, "version": capability_version},
        "catalogCandidates": catalog_candidates,
        "phase": phase,
        "pinned": pinned,
        "pluginHints": hints,
        "target": {"id": target_id, "kind": target_kind},
    }
    if not catalog_candidates:
        snapshot["hint"] = (
            "run mint integrations search with --capability and --target-kind, "
            "then mint integrations add and mint integrations update"
        )
    return snapshot
