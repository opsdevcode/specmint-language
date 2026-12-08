from __future__ import annotations

import json

from test_mint_cli import _run


def test_integrations_list_includes_catalog_plugin_discovery() -> None:
    code, out, err = _run(["integrations", "list"])
    assert code == 0, err
    payload = json.loads(out)
    assert payload["pluginDiscovery"] is True
    assert payload["network"] is False
    identities = {item["identity"] for item in payload["catalog"]}
    assert "repo.gitlab.plan" in identities
    gitlab = next(item for item in payload["catalog"] if item["identity"] == "repo.gitlab.plan")
    assert gitlab["plugin"]["executable"] == "mint-integration-gitlab"
    assert gitlab["plugin"]["origin"] == "github"
    assert gitlab["plugin"]["release"]["repository"] == "opsdevcode/mint-integration-gitlab"


def test_integrations_resolve_unavailable_includes_diagnostic_snapshot(tmp_path) -> None:
    project = tmp_path / "demo"
    project.mkdir()
    (project / "main.mint").write_text(
        "\n".join(
            [
                "mint v0",
                "",
                "automation as-local-marker-1 {",
                '  owner "platform@opsdevcode.com"',
                '  intent "resolve diagnostic snapshot"',
                "  use local.sandbox.ensure_marker v1alpha1",
                "  sandbox fixture-alpha",
                "  evidence marker.present",
                "  require authorization",
                "  forbid mutation",
                "  status draft",
                "}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (project / "mint.toml").write_text(
        "\n".join(
            [
                'schema = "mint.project/v0"',
                'name = "demo"',
                'edition = "v0"',
                'root = "main.mint"',
                'units = ["main.mint"]',
                "",
            ]
        ),
        encoding="utf-8",
    )
    code, out, err = _run(
        [
            "integrations",
            "resolve",
            "--project",
            str(project),
            "--capability",
            "repo.jenkins.plan",
            "--capability-version",
            "v1alpha1",
            "--target",
            "demo-job",
            "--target-kind",
            "repo.jenkins",
            "--phase",
            "plan",
        ]
    )
    assert code == 1
    assert out == ""
    problem = json.loads(err)
    assert problem["code"] == "MINT_REALIZATION"
    snapshot = problem["snapshot"]
    assert snapshot["capability"]["id"] == "repo.jenkins.plan"
    assert snapshot["target"]["kind"] == "repo.jenkins"
    assert "hint" in snapshot
