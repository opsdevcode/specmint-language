from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOCS_SITE = (REPO / ".github" / "workflows" / "docs-site.yml").read_text(encoding="utf-8")
ARTIFACT_ROOT = REPO / "website" / "artifact"

REQUIRED_URL_FRAGMENTS = (
    "https://opsdevco.de",
    "https://mint.opsdevco.de",
    "All products",
    'aria-label="OpsDevCode ecosystem"',
)


def _assert_actions_are_pinned(workflow: str) -> None:
    for line in workflow.splitlines():
        stripped = line.strip()
        if not stripped.startswith("uses:"):
            continue
        spec = stripped.split("uses:", 1)[1].strip()
        if spec.startswith("./"):
            continue
        sha = spec.partition("@")[2].split()[0]
        assert len(sha) == 40, spec
        assert all(ch in "0123456789abcdef" for ch in sha), spec


def test_docs_site_workflow_builds_and_uploads_without_package_publish() -> None:
    assert "pull_request:" in DOCS_SITE
    assert "website/build.sh" in DOCS_SITE
    assert "mint-docs-site" in DOCS_SITE
    assert "website/artifact" in DOCS_SITE
    assert "actions/upload-artifact@" in DOCS_SITE
    assert "actions/deploy-pages@" not in DOCS_SITE
    assert "python -m build" not in DOCS_SITE
    assert "gh-action-pypi-publish" not in DOCS_SITE
    assert "docker/build-push-action" not in DOCS_SITE
    assert "docker push" not in DOCS_SITE
    assert "release:" not in DOCS_SITE
    _assert_actions_are_pinned(DOCS_SITE)


def test_built_artifact_includes_ecosystem_navigation() -> None:
    if not (ARTIFACT_ROOT / "index.html").is_file():
        return
    for relative in ("index.html", "docs/quickstart/index.html"):
        html = (ARTIFACT_ROOT / relative).read_text(encoding="utf-8")
        for fragment in REQUIRED_URL_FRAGMENTS:
            assert fragment in html, f"{relative}: missing {fragment}"
