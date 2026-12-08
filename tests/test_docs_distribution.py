from __future__ import annotations

import importlib.util
import subprocess
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PAGES = (REPO / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
README = (REPO / "README.md").read_text(encoding="utf-8")
CANONICAL_SITE_URL = "https://mint.opsdevco.de/"
FALLBACK_SITE_URL = "https://opsdevcode.github.io/specmint-language/"
SUPERSEDED_RELEASE_PINS = ("0.1.0a2", "0.1.0-alpha.2")
CURRENT_INSTALL_DOCS = (
    REPO / "README.md",
    REPO / "docs" / "index.md",
    REPO / "docs" / "quickstart.md",
    REPO / "docs" / "releases.md",
    REPO / "docs" / "compatibility.md",
    REPO / "docs" / "standalone.md",
    REPO / "docs" / "site" / "home.md",
    REPO / "docs" / "site" / "install.md",
    REPO / "docs" / "site" / "downloads.md",
    REPO / "docs" / "site" / "compiler.md",
    REPO / "docs" / "site" / "examples.md",
    REPO / "docs" / "site" / "cli.md",
    REPO / "docs" / "site" / "editor.md",
    REPO / "docs" / "site" / "platform.md",
    REPO / "docs" / "roadmap.md",
    REPO / "editors" / "vscode" / "README.md",
    REPO / "specification" / "mint" / "v0" / "editor.md",
)
RELEASES_URL = "https://github.com/opsdevcode/specmint-language/releases"
MARKETPLACE_PUBLISH_CLAIMS = (
    "publishes that same VSIX to",
    "VS Code Marketplace (`VSCE_PAT`)",
    "Open VSX (`OVSX_PAT`)",
)
ECOSYSTEM_NAV_HREFS = (
    'href="https://opsdevco.de"',
    'href="https://opsdevco.de/products"',
    'href="https://opsdevco.de/products/mint"',
    'href="https://repave.opsdevco.de"',
    'href="https://overpass.opsdevco.de"',
    'href="https://toll.opsdevco.de"',
    'href="https://dispatch.opsdevco.de"',
    'href="https://mint.opsdevco.de"',
    'href="https://lantern.opsdevco.de"',
)

PUBLIC_ROUTE_DIRS = (
    "",
    "docs",
    "docs/quickstart",
    "install",
    "language",
    "compiler",
    "examples",
    "cli",
    "editor",
    "integrations",
    "integrations/build",
    "downloads",
    "direction",
    "community",
    "playground",
    "platform",
)


def _current_versions() -> tuple[str, str]:
    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    semver = pyproject["project"]["version"]
    pep440 = semver.replace("-alpha.", "a")
    return semver, pep440


def test_current_install_docs_are_unpinned() -> None:
    semver, pep440 = _current_versions()
    assert "pipx install specmint" in README
    assert "uv tool install specmint" in README
    assert "pipx install specmint==" not in README
    assert "uv tool install specmint==" not in README
    for path in CURRENT_INSTALL_DOCS:
        text = path.read_text(encoding="utf-8")
        for pin in SUPERSEDED_RELEASE_PINS:
            assert pin not in text, f"{path} still pins superseded {pin}"
        assert f"pipx install specmint=={pep440}" not in text
        assert f"pipx install specmint=={semver}" not in text
        assert "/releases/latest" not in text
        for claim in MARKETPLACE_PUBLISH_CLAIMS:
            assert claim not in text, f"{path} still claims {claim}"


def test_compatibility_matrix_names_wave2_surfaces() -> None:
    text = (REPO / "docs" / "compatibility.md").read_text(encoding="utf-8")
    assert "search inspect add remove verify status update test" in text
    assert "one-shot stdio" in text
    assert "no daemon" in text
    assert "mint-integration-local" in text
    assert "mint-integration-github" in text
    assert "no integration PyPI claim" in text
    assert "Kubernetes snapshot integration" in text
    assert "pypi.org/project/mint-integration" not in text


def test_install_docs_are_github_first() -> None:
    readme = README
    assert "Install from VSIX" in readme
    assert "--install-extension" in readme
    assert RELEASES_URL in readme
    assert "VS Code Marketplace and Open VSX publication is deferred" in readme
    vscode_readme = (REPO / "editors" / "vscode" / "README.md").read_text(encoding="utf-8")
    assert "Install from VSIX" in vscode_readme
    assert "--install-extension" in vscode_readme
    assert RELEASES_URL in vscode_readme
    releases = (REPO / "docs" / "releases.md").read_text(encoding="utf-8")
    assert "The VSIX stays on the GitHub Release" in releases
    assert "VSCE_PAT" in releases
    assert "OVSX_PAT" in releases
    assert RELEASES_URL in (REPO / "docs" / "index.md").read_text(encoding="utf-8")
    quickstart = (REPO / "docs" / "quickstart.md").read_text(encoding="utf-8")
    assert "Install from VSIX" in quickstart
    assert RELEASES_URL in quickstart


def test_canonical_docs_url_is_mint_domain() -> None:
    assert CANONICAL_SITE_URL in README
    assert FALLBACK_SITE_URL in README
    assert 'Documentation = "https://mint.opsdevco.de/"' in (REPO / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    index = (REPO / "docs" / "index.md").read_text(encoding="utf-8")
    assert CANONICAL_SITE_URL in index
    assert FALLBACK_SITE_URL in index
    assert "GitHub Pages for this repository is not enabled" not in index


def test_pages_custom_domain_removal_script_does_not_disable_pages() -> None:
    script = (REPO / "scripts" / "remove_pages_custom_domain.sh").read_text(encoding="utf-8")
    assert "-F https_enforced" not in script
    assert "https_enforced=false" not in script
    assert "-f 'source[branch]=main'" in script
    assert 'cname=""' in script
    assert "DELETE" not in script
    assert "repos/${REPO}/pages" in script


def test_pages_workflow_deploys_static_docs() -> None:
    assert "actions/deploy-pages@" in PAGES
    assert "scripts/build_docs_site.py" in PAGES
    assert "build_docs_site.py --cname" not in PAGES
    assert "build_docs_site.py --out site --cname" not in PAGES
    assert "--include-tag-snapshots" in PAGES
    assert "pull_request:" in PAGES
    assert "mint-docs-site" in PAGES
    assert "Pages disabled at org" not in PAGES
    assert "skip:" not in PAGES
    assert ":latest" not in PAGES
    assert "tag: latest" not in PAGES
    assert "/releases/latest" not in PAGES
    assert "umami" not in PAGES.lower()
    assert "gtm" not in PAGES.lower()
    for line in PAGES.splitlines():
        stripped = line.strip()
        if not stripped.startswith("uses:"):
            continue
        spec = stripped.split("uses:", 1)[1].strip()
        sha = spec.partition("@")[2].split()[0]
        assert len(sha) == 40, spec
        assert all(ch in "0123456789abcdef" for ch in sha), spec


def test_home_sample_tracks_local_marker_example() -> None:
    sample = (REPO / "examples" / "projects" / "local-marker" / "main.mint").read_text(
        encoding="utf-8"
    )
    home = (REPO / "docs" / "site" / "home.md").read_text(encoding="utf-8")
    assert sample.strip() in home
    assert "mintlang.dev" not in home
    assert "production-ready" not in home
    assert "/releases/latest" not in home


def test_generated_site_includes_ecosystem_company_and_sibling_hrefs(tmp_path: Path) -> None:
    out = tmp_path / "site"
    built = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "build_docs_site.py"), "--out", str(out)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert built.returncode == 0, built.stderr
    semver, _ = _current_versions()
    for route in ("", "docs/quickstart"):
        page = out / route / "index.html" if route else out / "index.html"
        html = page.read_text(encoding="utf-8")
        assert 'aria-label="OpsDevCode ecosystem"' in html
        assert f"<code>v{semver}</code>" in html
        assert "Commercial funnel" not in html
        for href in ECOSYSTEM_NAV_HREFS:
            assert href in html, f"{route}: missing {href}"


def test_docs_site_builds_public_routes(tmp_path: Path) -> None:
    out = tmp_path / "site"
    built = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "build_docs_site.py"), "--out", str(out)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert built.returncode == 0, built.stderr
    index = (out / "index.html").read_text(encoding="utf-8")
    assert "Mint" in index
    assert 'rel="canonical" href="https://mint.opsdevco.de/"' in index
    assert FALLBACK_SITE_URL in index
    assert '"@type":"SoftwareApplication"' in index
    assert "mint apply" in index
    assert "Marketplace" not in index or "deferred" in index.lower() or "not" in index.lower()
    assert not (out / "CNAME").exists()
    assert (out / "versions" / "index.html").is_file()
    versions = (out / "versions" / "index.html").read_text(encoding="utf-8")
    assert "specification/mint/v0/language.html" in versions
    assert FALLBACK_SITE_URL in versions
    assert "umami" not in index.lower()
    assert "/releases/latest" not in index
    for route in PUBLIC_ROUTE_DIRS:
        page = out / route / "index.html" if route else out / "index.html"
        assert page.is_file(), route
        html = page.read_text(encoding="utf-8")
        canonical = CANONICAL_SITE_URL if not route else CANONICAL_SITE_URL + route + "/"
        assert f'rel="canonical" href="{canonical}"' in html
        assert "og:title" in html
        assert "mint apply" not in html.lower() or "no" in html.lower() or "not" in html.lower()
    assert (out / "docs" / "quickstart.html").is_file()
    quickstart_redirect = (out / "docs" / "quickstart.html").read_text(encoding="utf-8")
    assert "http-equiv" in quickstart_redirect
    assert "quickstart/index.html" in quickstart_redirect
    playground = (out / "playground" / "index.html").read_text(encoding="utf-8")
    assert "https://opsdevco.de/labs" in playground
    assert "https://opsdevco.de/labs/create" in playground
    platform = (out / "platform" / "index.html").read_text(encoding="utf-8")
    assert "Repave" in platform
    assert "does" in platform.lower()
    robots = (out / "robots.txt").read_text(encoding="utf-8")
    assert "Sitemap: https://mint.opsdevco.de/sitemap.xml" in robots
    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert "https://mint.opsdevco.de/docs/quickstart/" in sitemap
    assert "https://mint.opsdevco.de/integrations/build/" in sitemap
    assert (out / "specification" / "mint" / "v0" / "language.html").is_file()
    assert (out / "specification" / "mint" / "v0" / "grammar.ebnf").is_file()
    assert (out / ".nojekyll").is_file()
    quickstart = (out / "docs" / "quickstart" / "index.html").read_text(encoding="utf-8")
    assert "pipx install specmint" in quickstart
    assert "Install from VSIX" in quickstart
    assert "0.1.0a2" not in quickstart
    assert '<pre tabindex="0">' in quickstart
    assert "<pre>" not in quickstart.replace('<pre tabindex="0">', "")
    assert "pre:focus" in quickstart
    assert "pre code {" in quickstart
    assert "color: inherit" in quickstart
    assert "color: #1A1F1C" in quickstart
    assert RELEASES_URL in index
    assert "Skip to content" in index
    assert "--paper: #F3EFE6" in index
    assert "--accent: #3F6F5B" in index
    assert "IBM Plex Sans" in index
    assert "fonts.googleapis.com" in index
    assert 'aria-current="page"' in index
    assert 'class="lockup"' in index
    assert "by OpsDevCode" in index
    assert 'class="nav-toggle"' in index
    assert 'aria-label="Menu"' in index
    assert "a code {" in index
    assert "umami" not in index.lower()
    assert "Until that hostname answers" not in index
    assert "&lt;https://mint.opsdevco.de/&gt;" not in index
    assert "color-scheme: light dark" not in index
    assert "gtm" not in index.lower()
    assert "mintlang.dev" not in index
    assert 'class="hero"' in index
    assert 'class="code-panel"' in index
    assert 'class="cta"' in index
    assert "overflow-x: hidden" in index
    assert "as-local-marker-1" in index
    assert "examples/projects/local-marker/main.mint" in index
    assert "pipx install specmint" in index
    assert "not a Repave product page" in index
    assert "og:image" in index
    assert "assets/social.png" in index
    assert 'rel="icon"' in index
    assert "theme-color" in index
    assert ">CLI</a>" in index
    assert (out / "assets" / "favicon.svg").is_file()
    assert (out / "assets" / "social.png").is_file()
    assert (out / "assets" / "apple-touch-icon.png").is_file()
    social = (out / "assets" / "social.png").read_bytes()
    assert social.startswith(b"\x89PNG")
    compiler = (out / "compiler" / "index.html").read_text(encoding="utf-8")
    assert "sha256:fa15292dd1ac5ffb6d6a8e6d9d3897b594546c67e40a4d8b39f054f8f231052a" in compiler
    assert "parse" in compiler
    assert "MintIR lowering" in compiler
    examples = (out / "examples" / "index.html").read_text(encoding="utf-8")
    assert "examples/projects/local-marker/main.mint" in examples
    assert "examples/projects/modules/main.mint" in examples
    cli = (out / "cli" / "index.html").read_text(encoding="utf-8")
    assert "Emit canonical MintIR" in cli
    assert ">apply<" not in cli
    assert "Deprecated alias" in cli
    assert "integrations_cmd" not in cli
    assert "adapters_cmd" not in cli
    assert "<h2>mint integrations</h2>" in cli
    assert "IBM Plex Mono" in quickstart
    install = (out / "install" / "index.html").read_text(encoding="utf-8")
    assert "pipx install specmint" in install
    assert "/releases/latest" not in install
    editor = (out / "editor" / "index.html").read_text(encoding="utf-8")
    assert "mint lsp" in editor
    assert "Apache-2.0" in editor
    assert "Marketplace" in editor
    downloads = (out / "downloads" / "index.html").read_text(encoding="utf-8")
    semver, pep440 = _current_versions()
    assert "specmint-" in downloads
    assert "mint-language-" in downloads
    assert "SHA256SUMS" in downloads
    assert "v1.0.0-alpha.1" in downloads
    assert "not a 1.0 product" in downloads
    assert semver in downloads
    assert f"v{semver}" in downloads
    assert pep440 in downloads
    newest_at = downloads.find("Newest local")
    if newest_at != -1:
        newest_blob = downloads[newest_at : newest_at + 240]
        assert f"v{semver}" in newest_blob
        assert "v0.9.0-alpha.2" not in newest_blob
    direction = (out / "direction" / "index.html").read_text(encoding="utf-8")
    assert "mint.opsdevco.de" in direction
    assert "until DNS/hosting is owned" not in direction
    community = (out / "community" / "index.html").read_text(encoding="utf-8")
    assert "discord" not in community.lower()
    assert "slack" not in community.lower()
    assert "Marketplace" in community
    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert "https://mint.opsdevco.de/cli/" in sitemap
    assert "https://mint.opsdevco.de/examples/" in sitemap
    assert "https://mint.opsdevco.de/compiler/" in sitemap
    assert "https://mint.opsdevco.de/install/" in sitemap
    assert "https://mint.opsdevco.de/editor/" in sitemap
    assert "https://mint.opsdevco.de/direction/" in sitemap
    assert "mintlang.dev" not in compiler
    assert "mintlang.dev" not in downloads
    assert "mintlang.dev" not in direction
    main = index.split("<main", 1)[1].split("</main>", 1)[0]
    footer = index.split("<footer", 1)[1]
    assert "as-local-marker-1" in main
    assert "not production-ready" not in main.lower()
    assert "not production-ready" in footer.lower()
    assert "not a customer runtime sku" in footer.lower()
    assert "Apache-2.0" in footer
    assert 'aria-label="OpsDevCode ecosystem"' in index
    assert 'class="ecosystem-nav"' in index
    for href in ECOSYSTEM_NAV_HREFS:
        assert href in index, href
    quickstart_html = (out / "docs" / "quickstart" / "index.html").read_text(encoding="utf-8")
    for href in ECOSYSTEM_NAV_HREFS:
        assert href in quickstart_html, href
    assert "<pre>" not in index
    docs_index = (out / "docs" / "index.html").read_text(encoding="utf-8")
    assert "&lt;https://opsdevcode.github.io/specmint-language/&gt;" not in docs_index
    assert "until that host answers" not in docs_index.lower()
    assert "<h2>Start</h2>" in docs_index
    assert "<h2>Language</h2>" in docs_index
    assert "<h2>Integrations</h2>" in docs_index
    assert "<h2>Project</h2>" in docs_index
    assert "site/compiler" in docs_index or "compiler" in docs_index
    assert "CLI" in docs_index
    assert "Examples" in docs_index
    assert "Direction" in docs_index
    assert 'class="frame docs-index"' in docs_index
    assert 'class="code-panel"' in quickstart
    assert "Marketplace" not in index or "deferred" in index.lower()
    cnamed = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts" / "build_docs_site.py"),
            "--out",
            str(tmp_path / "cname-site"),
            "--cname",
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert cnamed.returncode == 0, cnamed.stderr
    assert (tmp_path / "cname-site" / "CNAME").read_text(encoding="utf-8").strip() == (
        "mint.opsdevco.de"
    )


def test_version_tags_sort_semver_not_lexicographic() -> None:
    spec = importlib.util.spec_from_file_location(
        "mint_build_docs_site", REPO / "scripts" / "build_docs_site.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tags = [
        "v0.9.0-alpha.2",
        "v0.11.1-alpha.2",
        "v0.2.0-alpha.2",
        "v0.10.0-alpha.2",
        "v0.11.0-alpha.2",
    ]
    ordered = sorted(tags, key=mod._version_tag_key)
    assert ordered[-1] == "v0.11.1-alpha.2"
    assert ordered[-2] == "v0.11.0-alpha.2"
    assert ordered[0] == "v0.2.0-alpha.2"
