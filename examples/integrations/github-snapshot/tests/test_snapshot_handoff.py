from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "implementation"))

from reference_server import CAPABILITY_BRANCH, STATUS_CHANGE, STATUS_SATISFIED, STATUS_UNKNOWN, handle

_DESIRED = {
    "requiredStatusChecks": [],
    "rules": {
        "allowDeletions": False,
        "allowForcePushes": False,
        "pullRequestRequired": True,
        "requireConversationResolution": True,
        "requiredApprovingReviewCount": 1,
    },
    "security": {},
    "settings": {},
}
_TARGET = {"id": "opsdevcode/specmint", "kind": "repo.github"}
_CAPABILITY = {"id": "repo.branch_protection", "version": "v1alpha1"}


def _snapshot(name: str) -> dict:
    return json.loads((ROOT / "snapshots" / name).read_text(encoding="utf-8"))


def _phase(phase: str, payload: dict) -> dict:
    return handle(
        {
            "id": phase,
            "jsonrpc": "2.0",
            "method": "phase",
            "params": {
                "integration": {"identity": "repo.github.plan", "version": "0.1.0"},
                "payload": payload,
                "phase": phase,
                "protocol": "mint.protocol/v0",
                "schema": "mint.protocol.request/v0",
            },
        }
    )


def test_satisfied_snapshot_reports_no_plan_operations() -> None:
    observed = _phase(
        "observe",
        {
            "capability": _CAPABILITY,
            "desired": _DESIRED,
            "snapshot": _snapshot("satisfied.json"),
            "target": _TARGET,
        },
    )
    body = observed["result"]["payload"]
    assert body["condition"] == STATUS_SATISFIED
    assert body["statuses"][CAPABILITY_BRANCH] == STATUS_SATISFIED
    planned = _phase(
        "plan",
        {
            "desired": _DESIRED,
            "observationDigest": body["digest"],
            "snapshot": _snapshot("satisfied.json"),
            "target": _TARGET,
        },
    )
    operations = planned["result"]["payload"]["operations"]
    assert operations == []


def test_proposed_change_snapshot_plans_rules_ensure() -> None:
    snap = _snapshot("proposed-change.json")
    observed = _phase(
        "observe",
        {
            "capability": _CAPABILITY,
            "desired": _DESIRED,
            "snapshot": snap,
            "target": _TARGET,
        },
    )
    body = observed["result"]["payload"]
    assert body["condition"] == STATUS_CHANGE
    assert body["statuses"][CAPABILITY_BRANCH] == STATUS_CHANGE
    planned = _phase(
        "plan",
        {
            "desired": _DESIRED,
            "observationDigest": body["digest"],
            "snapshot": snap,
            "target": _TARGET,
        },
    )
    operations = planned["result"]["payload"]["operations"]
    assert len(operations) == 1
    assert operations[0]["action"] == "rules.ensure"
    assert operations[0]["desired"]["pullRequestRequired"] is True


def test_unknown_rules_fail_closed_on_plan() -> None:
    observed = _phase(
        "observe",
        {
            "capability": _CAPABILITY,
            "desired": _DESIRED,
            "snapshot": _snapshot("unknown-rules.json"),
            "target": _TARGET,
        },
    )
    body = observed["result"]["payload"]
    assert body["condition"] == STATUS_UNKNOWN
    planned = _phase(
        "plan",
        {
            "desired": _DESIRED,
            "observationDigest": body["digest"],
            "snapshot": _snapshot("unknown-rules.json"),
            "target": _TARGET,
        },
    )
    assert planned["error"]["code"] == "MINT_SNAPSHOT"