"""Track C: in-tree github-snapshot integration pilot (snapshot handoff only)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from test_mint_cli import _run

_PILOT = Path(__file__).resolve().parents[1] / "examples" / "integrations" / "github-snapshot"
_SERVER = _PILOT / "implementation" / "reference_server.py"


def test_integrations_conformance_for_github_snapshot_pilot() -> None:
    code, out, err = _run(["integrations", "test", "--local", str(_PILOT)])
    assert code == 0, err
    body = json.loads(out)
    assert body["ok"] is True
    assert body["executeRefused"] is True
    assert body["identity"] == "repo.github.plan"


def test_pilot_rejects_non_canonical_snapshot_fields() -> None:
    sys.path.insert(0, str(_PILOT / "implementation"))
    from reference_server import handle

    response = handle(
        {
            "id": "plan",
            "jsonrpc": "2.0",
            "method": "phase",
            "params": {
                "payload": {
                    "desired": {
                        "requiredStatusChecks": [],
                        "rules": {"pullRequestRequired": True},
                        "security": {},
                        "settings": {},
                    },
                    "snapshot": {
                        "branchProtection": {},
                        "identity": {"name": "demo", "owner": "example"},
                        "kind": "MintRepositorySnapshot",
                        "providerKind": "repo.github",
                        "schema": "mint.repository-snapshot/v0",
                    },
                    "target": {"id": "example/demo", "kind": "repo.github"},
                },
                "phase": "plan",
                "protocol": "mint.protocol/v0",
                "schema": "mint.protocol.request/v0",
            },
        }
    )
    assert response["error"]["code"] == "MINT_SNAPSHOT"
    assert "non-canonical" in response["error"]["message"] or "branchProtection" in str(
        response["error"]["message"]
    )


def test_manifest_digest_matches_server_bytes() -> None:
    import hashlib

    manifest = json.loads((_PILOT / "mint-integration.json").read_text(encoding="utf-8"))
    expected = "sha256:" + hashlib.sha256(_SERVER.read_bytes()).hexdigest()
    assert manifest["artifact"]["digest"] == expected
