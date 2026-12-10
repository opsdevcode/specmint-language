#!/usr/bin/env python3
"""Build the public Mint language site from markdown in this repository."""

from __future__ import annotations

import argparse
import ast
import hashlib
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import zlib
from contextvars import ContextVar
from pathlib import Path

CANONICAL_SITE_URL = "https://mint.opsdevco.de/"
FALLBACK_SITE_URL = "https://opsdevcode.github.io/specmint-language/"
RELEASES_URL = "https://github.com/opsdevcode/specmint-language/releases"
PRODUCT_URL = "https://opsdevco.de/products/mint"
OPSDEVCODE_URL = "https://opsdevco.de"
OPSDEVCODE_PRODUCTS_URL = "https://opsdevco.de/products"
MINT_PUBLIC_URL = CANONICAL_SITE_URL.rstrip("/")
ECOSYSTEM_PRODUCT_SITES: tuple[tuple[str, str], ...] = (
    ("https://repave.opsdevco.de", "Repave"),
    ("https://overpass.opsdevco.de", "Overpass"),
    ("https://toll.opsdevco.de", "Toll"),
    ("https://dispatch.opsdevco.de", "Dispatch"),
    (MINT_PUBLIC_URL, "Mint"),
    ("https://lantern.opsdevco.de", "Lantern"),
)
ECOSYSTEM_NAV_HREFS: frozenset[str] = frozenset(
    {OPSDEVCODE_URL, OPSDEVCODE_PRODUCTS_URL, *(url for url, _ in ECOSYSTEM_PRODUCT_SITES)}
)
MAX_TAG_SNAPSHOTS = 12

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE = re.compile(r"^```([A-Za-z0-9_+-]*)(?:\s+(\S+))?\s*$")
_HOME_SAMPLE = re.compile(
    r"(?P<lead>.*?)(?P<sample><figure class=\"code-panel\"[^>]*>.*?</figure>)(?P<rest>.*)",
    re.DOTALL,
)
_UL = re.compile(r"^[-*]\s+(.*)$")
_OL = re.compile(r"^(\d+)\.\s+(.*)$")
_TABLE_ROW = re.compile(r"^\|(.+)\|$")
_TABLE_SEP = re.compile(r"^\|[\s:|-]+\|$")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_INLINE_CODE = re.compile(r"`([^`]+)`")
_BOLD = re.compile(r"\*\*([^*]+)\*\*")
_AUTOLINK = re.compile(r"&lt;(https?://[^&\s<>]+)&gt;")
FONTS_HREF = (
    "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500"
    "&family=IBM+Plex+Sans:wght@400;500;600"
    "&family=IBM+Plex+Serif:wght@400;500&display=swap"
)
SITE_CSS = """
    :root {
      color-scheme: light;
      --paper: #F3EFE6;
      --elevated: #F7F4ED;
      --muted-fill: #E7E1D4;
      --ink: #1A1F1C;
      --secondary: #3F433F;
      --muted: #5C615A;
      --rule: #C9C2B3;
      --accent: #3F6F5B;
      --frame: min(100% - 2.5rem, 42rem);
      --home-frame: min(100% - 2.5rem, 76rem);
      --header-frame: min(100% - 2.5rem, 76rem);
    }
    html, body {
      margin: 0;
      background: var(--paper);
      color: var(--ink);
    }
    body {
      font-family: "IBM Plex Sans", ui-sans-serif, system-ui, sans-serif;
      line-height: 1.6;
      font-synthesis: none;
      min-height: 100vh;
    }
    .skip-link {
      position: absolute;
      left: 0.75rem;
      top: 0.75rem;
      transform: translateY(-200%);
      background: var(--ink);
      color: var(--paper);
      padding: 0.4rem 0.7rem;
      z-index: 40;
    }
    .skip-link:focus { transform: none; }
    html, body { max-width: 100%; overflow-x: hidden; }
    .frame { width: var(--frame); max-width: 100%; margin-inline: auto; box-sizing: border-box; }
    .site-header {
      position: sticky;
      top: 0;
      z-index: 20;
      border-bottom: 1px solid var(--rule);
      background: color-mix(in srgb, var(--paper) 92%, transparent);
      backdrop-filter: blur(12px);
    }
    .header-inner {
      width: var(--header-frame);
      max-width: 100%;
      margin-inline: auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem 1rem;
      padding: 0.65rem 0;
      box-sizing: border-box;
    }
    .lockup {
      display: flex;
      align-items: center;
      gap: 0.65rem;
      color: var(--ink);
      text-decoration: none;
    }
    .lockup .mark { color: var(--accent); display: block; flex-shrink: 0; }
    .lockup-text { display: flex; flex-direction: column; line-height: 1.15; }
    .product-name { font-weight: 600; }
    .byline { font-size: 0.75rem; color: var(--muted); }
    .nav-toggle-input {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
    }
    .nav-toggle {
      display: none;
      align-items: center;
      min-height: 2.75rem;
      padding: 0 0.75rem;
      border: 1px solid var(--rule);
      background: var(--elevated);
      color: var(--ink);
      font: inherit;
      font-size: 0.9rem;
      cursor: pointer;
      flex-shrink: 0;
    }
    .nav {
      display: flex;
      flex-wrap: wrap;
      gap: 0.1rem 0.15rem;
    }
    .nav a {
      color: var(--secondary);
      text-decoration: none;
      font-size: 0.9rem;
      min-height: 2.75rem;
      display: inline-flex;
      align-items: center;
      padding: 0 0.55rem;
    }
    .nav a:hover, .lockup:hover { color: var(--ink); }
    .nav a[aria-current="page"] {
      color: var(--ink);
      box-shadow: inset 0 -2px 0 var(--accent);
    }
    .nav-toggle-input:focus-visible + .nav-toggle,
    .nav a:focus-visible,
    .lockup:focus-visible,
    .cta:focus-visible,
    a:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    @media (min-width: 64rem) {
      .nav-toggle-input { display: none; }
    }
    @media (max-width: 63.99rem) {
      .nav-toggle { display: inline-flex; }
      .nav {
        display: none;
        flex-basis: 100%;
        flex-direction: column;
        align-items: flex-start;
        padding: 0.25rem 0 0.5rem;
      }
      .nav-toggle-input:checked ~ .nav { display: flex; }
    }
    main.frame { padding: 2.25rem 0 4rem; }
    main.home { width: var(--home-frame); max-width: 100%; padding-top: 3rem; }
    .eyebrow {
      margin: 0 0 0.75rem;
      font-size: 0.75rem;
      font-weight: 600;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--muted);
    }
    h1, h2 {
      font-family: "IBM Plex Serif", ui-serif, Georgia, serif;
      font-weight: 400;
      line-height: 1.15;
      color: var(--ink);
    }
    h1 {
      font-size: clamp(1.85rem, 3.4vw, 2.35rem);
      letter-spacing: -0.02em;
      margin: 0 0 1rem;
      max-width: 22ch;
    }
    main.home h1 {
      font-size: clamp(2.15rem, 5vw, 3.35rem);
      font-weight: 400;
      max-width: 16ch;
      margin-bottom: 1.1rem;
    }
    h2 {
      font-size: 1.28rem;
      font-weight: 500;
      margin: 2.4rem 0 0.75rem;
    }
    h3 {
      font-family: "IBM Plex Sans", ui-sans-serif, system-ui, sans-serif;
      font-size: 1.02rem;
      font-weight: 600;
      line-height: 1.3;
      margin: 1.7rem 0 0.5rem;
    }
    p { margin: 0 0 1rem; overflow-wrap: break-word; }
    .lede { font-size: 1.125rem; color: var(--secondary); max-width: min(38rem, 100%); }
    ul, ol { margin: 0 0 1.15rem; padding-left: 1.2rem; }
    li + li { margin-top: 0.35rem; }
    a { color: var(--accent); }
    a:hover { color: var(--ink); }
    a code {
      background: transparent;
      color: inherit;
      padding: 0;
    }
    .cta-row {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin: 1.35rem 0 0;
    }
    .cta {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 2.75rem;
      padding: 0 1.05rem;
      border: 1px solid var(--ink);
      background: var(--ink);
      color: var(--paper);
      text-decoration: none;
      font-size: 0.95rem;
    }
    .cta:hover { color: var(--paper); background: var(--secondary); }
    .cta-secondary {
      background: transparent;
      color: var(--ink);
      border-color: var(--rule);
    }
    .cta-secondary:hover { color: var(--ink); background: var(--elevated); }
    .hero {
      display: grid;
      gap: 2rem;
      align-items: start;
      margin-bottom: 1.25rem;
    }
    .hero-copy, .hero-sample { min-width: 0; max-width: 100%; }
    @media (min-width: 64rem) {
      .hero {
        grid-template-columns: minmax(0, 1fr) minmax(22rem, 1.08fr);
        gap: 3rem;
        margin-bottom: 2rem;
      }
    }
    .hero-sample .code-panel { margin: 0; }
    .hero-sample p, .sample-note, .home-rest > p:first-child {
      color: var(--muted);
      font-size: 0.95rem;
    }
    .hero-sample p { margin-top: 0.75rem; }
    .home-rest h2 + ul {
      list-style: none;
      padding: 0;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
      gap: 0 1.25rem;
    }
    .home-rest h2 + ul li { margin: 0; }
    .home-rest h2 + ul a {
      display: flex;
      align-items: center;
      min-height: 2.75rem;
      border-bottom: 1px solid var(--rule);
      color: var(--ink);
      text-decoration: none;
    }
    .home-rest h2 + ul a:hover { color: var(--accent); }
    .code-panel {
      margin: 0 0 1.35rem;
      border: 1px solid var(--rule);
      background: var(--elevated);
      max-width: 100%;
    }
    .code-panel-chrome {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      padding: 0.45rem 0.9rem;
      border-bottom: 1px solid var(--rule);
      font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, monospace;
      font-size: 0.72rem;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: var(--secondary);
    }
    code {
      font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, monospace;
      font-size: 0.9em;
      background: var(--muted-fill);
      padding: 0.1em 0.3em;
    }
    pre {
      overflow: auto;
      max-width: 100%;
      margin: 0;
      padding: 0.95rem 1rem;
      background: var(--muted-fill);
      color: #1A1F1C;
      font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, monospace;
      -webkit-overflow-scrolling: touch;
    }
    .code-panel pre { border: 0; }
    pre:focus { outline: 2px solid var(--accent); outline-offset: 2px; }
    pre code {
      color: inherit;
      background: transparent;
      padding: 0;
      font-size: 0.9rem;
      line-height: 1.5;
    }
    .digest {
      font-family: "IBM Plex Mono", ui-monospace, SFMono-Regular, monospace;
      font-size: 0.82rem;
      overflow-wrap: anywhere;
      color: var(--secondary);
      margin: 0 0 1rem;
    }
    .identity p { max-width: min(42rem, 100%); }
    .cli-ref table, .example-index table { font-size: 0.92rem; }
    table { border-collapse: collapse; width: 100%; margin: 0 0 1.15rem; }
    th, td {
      border: 1px solid var(--rule);
      padding: 0.45rem 0.65rem;
      text-align: left;
    }
    th { background: var(--elevated); font-weight: 600; }
    main.docs-index h2 + ul {
      list-style: none;
      padding: 0;
      margin: 0 0 0.25rem;
    }
    main.docs-index h2 + ul li { margin: 0; }
    main.docs-index h2 + ul a {
      display: flex;
      align-items: center;
      min-height: 2.75rem;
      padding: 0.15rem 0;
      border-top: 1px solid var(--rule);
      color: var(--ink);
      text-decoration: none;
    }
    main.docs-index h2 + ul a:hover { color: var(--accent); }
    .site-footer {
      border-top: 1px solid var(--rule);
      padding: 1.5rem 0 2.5rem;
      font-size: 0.9rem;
      color: var(--muted);
    }
    .site-footer .frame { width: var(--header-frame); }
    .site-footer a { color: var(--secondary); }
    .ecosystem-nav {
      border-bottom: 1px solid var(--rule);
      background: var(--elevated);
    }
    .ecosystem-nav__scroll {
      width: var(--header-frame);
      max-width: 100%;
      margin-inline: auto;
      overflow-x: auto;
      overflow-y: hidden;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: thin;
      box-sizing: border-box;
    }
    .ecosystem-nav__links {
      display: flex;
      flex-wrap: nowrap;
      align-items: center;
      gap: 0.35rem 0.85rem;
      min-height: 2.35rem;
      margin: 0;
      padding: 0.35rem 0;
      list-style: none;
      font-family: "IBM Plex Mono", ui-monospace, monospace;
      font-size: 0.68rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      width: max-content;
      max-width: 100%;
    }
    .ecosystem-nav__link {
      flex: none;
      color: var(--muted);
      text-decoration: none;
      white-space: nowrap;
      padding: 0.2rem 0.05rem;
      min-height: 2.75rem;
      display: inline-flex;
      align-items: center;
    }
    .ecosystem-nav__link:hover { color: var(--ink); }
    .ecosystem-nav__link[aria-current="page"] {
      color: var(--ink);
      font-weight: 600;
    }
    .ecosystem-nav__link:focus-visible,
    .footer-ecosystem a:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    @media (min-width: 48rem) {
      .ecosystem-nav__links {
        flex-wrap: wrap;
        width: auto;
      }
    }
    .footer-ecosystem {
      margin: 1.25rem 0 0;
      padding-top: 1rem;
      border-top: 1px solid var(--rule);
      font-size: 0.85rem;
    }
    .footer-eco-label {
      margin: 0 0 0.5rem;
      font-family: "IBM Plex Mono", ui-monospace, monospace;
      font-size: 0.68rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .footer-ecosystem ul {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem 1rem;
    }
    .footer-ecosystem a {
      color: var(--secondary);
      text-decoration: none;
      min-height: 2.75rem;
      display: inline-flex;
      align-items: center;
    }
    .footer-ecosystem a:hover { color: var(--ink); }
    .footer-ecosystem a[aria-current="page"] {
      color: var(--ink);
      font-weight: 600;
    }
    a.byline {
      color: var(--muted);
      text-decoration: none;
    }
    a.byline:hover { color: var(--ink); }
    @media (max-width: 40rem) {
      :root {
        --frame: min(100% - 2rem, 42rem);
        --home-frame: min(100% - 2rem, 76rem);
        --header-frame: min(100% - 2rem, 76rem);
      }
    }
"""
MINT_MARK_SVG = """<svg class="mark" viewBox="0 0 32 32" width="32" height="32" aria-hidden="true" focusable="false"><g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="square" stroke-linejoin="miter"><path d="M7 10 H16"/><path d="M7 16 H16"/><path d="M7 22 H16"/><path d="M20 8 V24"/><path d="M20 16 H25"/></g></svg>"""

NAV: tuple[tuple[str, str], ...] = (
    ("docs", "Docs"),
    ("docs/quickstart", "Quickstart"),
    ("language", "Language"),
    ("cli", "CLI"),
    ("downloads", "Downloads"),
    ("community", "Community"),
)

PUBLIC_ROUTES: tuple[tuple[str, str], ...] = (
    ("", "docs/site/home.md"),
    ("docs", "docs/index.md"),
    ("docs/quickstart", "docs/quickstart.md"),
    ("install", "docs/site/install.md"),
    ("language", "docs/site/language.md"),
    ("compiler", "docs/site/compiler.md"),
    ("examples", "docs/site/examples.md"),
    ("cli", "docs/site/cli.md"),
    ("editor", "docs/site/editor.md"),
    ("integrations", "docs/site/integrations.md"),
    ("integrations/build", "docs/build-an-integration.md"),
    ("downloads", "docs/site/downloads.md"),
    ("direction", "docs/roadmap.md"),
    ("community", "docs/community.md"),
    ("playground", "docs/site/playground.md"),
    ("platform", "docs/site/platform.md"),
)

OBSOLETE_REDIRECTS: tuple[tuple[str, str], ...] = (
    ("docs/quickstart.html", "docs/quickstart"),
    ("docs/community.html", "community"),
    ("docs/build-an-integration.html", "integrations/build"),
    ("docs/releases.html", "downloads"),
    ("docs/roadmap.html", "direction"),
    ("docs/site/home.html", ""),
    ("docs/site/install.html", "install"),
    ("docs/site/language.html", "language"),
    ("docs/site/compiler.html", "compiler"),
    ("docs/site/examples.html", "examples"),
    ("docs/site/cli.html", "cli"),
    ("docs/site/editor.html", "editor"),
    ("docs/site/integrations.html", "integrations"),
    ("docs/site/downloads.html", "downloads"),
    ("docs/site/playground.html", "playground"),
    ("docs/site/platform.html", "platform"),
)

_GLYPHS: dict[str, tuple[str, ...]] = {
    "M": ("10001", "11011", "10101", "10001", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01110"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "·": ("00000", "00000", "00000", "00100", "00000", "00000", "00000"),
}


def _pep440(semver: str) -> str:
    return semver.replace("-alpha.", "a").replace("-beta.", "b")


def _ir_digest(payload: object) -> str:
    canonical = (
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _cli_commands(cli_path: Path) -> list[tuple[str, str, str]]:
    tree = ast.parse(cli_path.read_text(encoding="utf-8"), filename=str(cli_path))
    assigned: dict[str, str] = {}
    rows: list[tuple[str, str, str]] = []

    class Visitor(ast.NodeVisitor):
        def visit_Assign(self, node: ast.Assign) -> None:
            if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
                self.generic_visit(node)
                return
            value = node.value
            func = value.func if isinstance(value, ast.Call) else None
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "add_subparsers"
                and isinstance(func.value, ast.Name)
            ):
                parent = assigned.get(func.value.id, func.value.id)
                assigned[node.targets[0].id] = parent
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "add_parser"
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                name = str(node.args[0].value)
                help_text = ""
                for keyword in node.keywords:
                    if keyword.arg == "help" and isinstance(keyword.value, ast.Constant):
                        help_text = str(keyword.value.value)
                owner = "mint"
                if isinstance(func.value, ast.Name):
                    owner = assigned.get(func.value.id, func.value.id)
                    if owner in {"sub", "parser"}:
                        owner = "mint"
                    else:
                        owner = owner.removesuffix("_sub").removesuffix("_cmd")
                        owner = owner.replace("_", " ")
                        if owner == "snapshot":
                            owner = "repository snapshot"
                rows.append((owner, name, help_text))
            self.generic_visit(node)

    Visitor().visit(tree)
    return rows


def _cli_reference_html(repo: Path) -> str:
    rows = _cli_commands(repo / "src" / "opsdevcode_specmint" / "mint" / "cli.py")
    names = {name for _, name, _ in rows}
    if "apply" in names:
        raise RuntimeError("CLI reference must not list mint apply")
    groups: dict[str, list[tuple[str, str]]] = {}
    for owner, name, help_text in rows:
        groups.setdefault(owner, []).append((name, help_text))
    parts = ['<section class="cli-ref" aria-label="Command reference">']
    for owner, items in groups.items():
        heading = "mint" if owner == "mint" else f"mint {owner}"
        parts.append(f"<h2>{html.escape(heading)}</h2>")
        if owner == "adapters":
            parts.append("<p>Deprecated alias of <code>mint integrations</code>.</p>")
        parts.append("<table><thead><tr><th>Command</th><th>Help</th></tr></thead><tbody>")
        for name, help_text in items:
            parts.append(
                "<tr>"
                f"<td><code>{html.escape(name)}</code></td>"
                f"<td>{html.escape(help_text)}</td>"
                "</tr>"
            )
        parts.append("</tbody></table>")
    parts.append("</section>")
    return "\n".join(parts)


def _example_blurb(readme: Path) -> str:
    if not readme.is_file():
        return ""
    lines: list[str] = []
    for line in readme.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if not stripped:
            if lines:
                break
            continue
        if stripped.startswith("```"):
            break
        lines.append(stripped)
    return " ".join(lines)


def _examples_html(repo: Path) -> str:
    root = repo / "examples" / "projects"
    parts = ['<section class="example-index" aria-label="Project examples">']
    for project in sorted(path for path in root.iterdir() if path.is_dir()):
        mint = project / "main.mint"
        if not mint.is_file():
            continue
        rel = mint.relative_to(repo).as_posix()
        blurb = _example_blurb(project / "README.md")
        parts.append(f"<h2>{html.escape(project.name)}</h2>")
        if blurb:
            parts.append(f"<p>{html.escape(blurb)}</p>")
        source = mint.read_text(encoding="utf-8").rstrip() + "\n"
        parts.append(_code_panel(source, lang="mint", label=rel))
        expected = project / "expected" / "mint-ir.json"
        plan = project / "plan.json"
        if expected.is_file():
            digest = _ir_digest(json.loads(expected.read_text(encoding="utf-8")))
            parts.append(f'<p class="digest">Recorded MintIR digest {html.escape(digest)}</p>')
        elif plan.is_file():
            payload = json.loads(plan.read_text(encoding="utf-8"))
            digest = str(payload.get("provenance", {}).get("irDigest", ""))
            if digest:
                parts.append(
                    f'<p class="digest">Plan-recorded MintIR digest {html.escape(digest)}</p>'
                )
    parts.append("</section>")
    return "\n".join(parts)


def _compiler_evidence_html(repo: Path) -> str:
    local = repo / "examples" / "projects" / "local-marker"
    minimal_ir = repo / "examples" / "projects" / "minimal" / "expected" / "mint-ir.json"
    plan = json.loads((local / "plan.json").read_text(encoding="utf-8"))
    ir = json.loads(minimal_ir.read_text(encoding="utf-8"))
    digest = _ir_digest(ir)
    recorded = str(plan["provenance"]["irDigest"])
    excerpt = json.dumps(
        {
            "apiVersion": ir["apiVersion"],
            "kind": ir["kind"],
            "language": ir["language"],
            "unit": {
                "id": ir["unit"]["id"],
                "verb": ir["unit"]["verb"],
                "constraints": ir["unit"]["constraints"],
            },
        },
        indent=2,
        ensure_ascii=False,
    )
    return (
        '<section class="evidence" aria-label="Recorded compiler evidence">'
        "<h2>local-marker source</h2>"
        + _code_panel(
            (local / "main.mint").read_text(encoding="utf-8").rstrip() + "\n",
            lang="mint",
            label="examples/projects/local-marker/main.mint",
        )
        + "<h2>Canonical MintIR excerpt</h2>"
        + _code_panel(
            excerpt + "\n",
            lang="json",
            label="examples/projects/minimal/expected/mint-ir.json",
        )
        + f'<p class="digest">Canonical digest {html.escape(digest)}</p>'
        + f'<p class="digest">Plan-recorded digest {html.escape(recorded)}</p>'
        + "</section>"
    )


def _releases_html(repo: Path) -> str:
    version = _software_version(repo)
    pep440 = _pep440(version)
    tags = _list_version_tags(repo)
    newest = tags[-1] if tags else f"v{version}"
    assets = [
        f"specmint-{pep440}-py3-none-any.whl",
        f"specmint-{pep440}.tar.gz",
        f"mint-language-{version}.vsix",
        "SHA256SUMS",
        "specmint.spdx.json",
    ]
    parts = [
        "<h2>This tree</h2>",
        f"<p>Package version <code>{html.escape(version)}</code> "
        f"(GitHub prerelease spelling <code>v{html.escape(version)}</code>). "
        "Asset names follow that spelling when a matching GitHub prerelease exists. "
        "Do not treat them as an install pin.</p>",
        "<ul>",
    ]
    parts.extend(f"<li><code>{html.escape(name)}</code></li>" for name in assets)
    parts.append("</ul>")
    if tags:
        href = html.escape(f"{RELEASES_URL}/tag/{newest}", quote=True)
        parts.append(
            f"<p>Newest local <code>v0.*</code> tag: "
            f'<a href="{href}"><code>{html.escape(newest)}</code></a>.</p>'
        )
        parts.append("<h2>Local v0 tags</h2><ul>")
        recent = reversed(tags[-MAX_TAG_SNAPSHOTS:])
        parts.extend(f"<li><code>{html.escape(tag)}</code></li>" for tag in recent)
        parts.append("</ul>")
    parts.append(
        "<p>A leftover <code>v1.0.0-alpha.1</code> tag exists from an early "
        "semantic-release experiment. It is not a 1.0 product and is not listed here.</p>"
    )
    return "\n".join(parts)


def _png(width: int, height: int, pixels: bytearray) -> bytes:
    rows = bytearray()
    stride = width * 3
    for y in range(height):
        rows.append(0)
        start = y * stride
        rows.extend(pixels[start : start + stride])
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


def _fill_rgb(width: int, height: int, color: tuple[int, int, int]) -> bytearray:
    pixel = bytes(color)
    return bytearray(pixel * (width * height))


def _set_pixel(pixels: bytearray, width: int, x: int, y: int, color: tuple[int, int, int]) -> None:
    if x < 0 or y < 0:
        return
    idx = (y * width + x) * 3
    if idx < 0 or idx + 2 >= len(pixels):
        return
    pixels[idx : idx + 3] = bytes(color)


def _draw_line(
    pixels: bytearray,
    width: int,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: tuple[int, int, int],
    thickness: int,
) -> None:
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    x, y = x0, y0
    while True:
        for tx in range(-thickness, thickness + 1):
            for ty in range(-thickness, thickness + 1):
                _set_pixel(pixels, width, x + tx, y + ty, color)
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy


def _draw_text(
    pixels: bytearray,
    width: int,
    origin_x: int,
    origin_y: int,
    text: str,
    color: tuple[int, int, int],
    scale: int,
) -> None:
    x = origin_x
    for char in text.upper():
        glyph = _GLYPHS.get(char)
        if glyph is None:
            x += 6 * scale
            continue
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit != "1":
                    continue
                for dy in range(scale):
                    for dx in range(scale):
                        _set_pixel(
                            pixels,
                            width,
                            x + col * scale + dx,
                            origin_y + row * scale + dy,
                            color,
                        )
        x += 6 * scale


def _write_social_png(path: Path, *, width: int, height: int, title: str, subtitle: str) -> None:
    paper = (243, 239, 230)
    ink = (26, 31, 28)
    accent = (63, 111, 91)
    pixels = _fill_rgb(width, height, paper)
    if width == height:
        scale = max(1, width // 32)
        ox, oy = width // 8, height // 8

        def mark_line(x0: int, y0: int, x1: int, y1: int) -> None:
            _draw_line(
                pixels,
                width,
                ox + x0 * scale,
                oy + y0 * scale,
                ox + x1 * scale,
                oy + y1 * scale,
                accent,
                scale,
            )

        mark_line(7, 10, 16, 10)
        mark_line(7, 16, 16, 16)
        mark_line(7, 22, 16, 22)
        mark_line(20, 8, 20, 24)
        mark_line(20, 16, 25, 16)
    else:
        mark_x, mark_y, mark = 80, height // 2 - 80, 8
        _draw_line(pixels, width, mark_x, mark_y + 20, mark_x + 90, mark_y + 20, accent, mark)
        _draw_line(pixels, width, mark_x, mark_y + 80, mark_x + 90, mark_y + 80, accent, mark)
        _draw_line(
            pixels, width, mark_x, mark_y + 140, mark_x + 90, mark_y + 140, accent, mark
        )
        _draw_line(
            pixels, width, mark_x + 130, mark_y, mark_x + 130, mark_y + 160, accent, mark
        )
        _draw_line(
            pixels,
            width,
            mark_x + 130,
            mark_y + 80,
            mark_x + 180,
            mark_y + 80,
            accent,
            mark,
        )
        _draw_text(pixels, width, 300, height // 2 - 70, title, ink, 8)
        if subtitle:
            _draw_text(pixels, width, 300, height // 2 + 20, subtitle, accent, 4)
    path.write_bytes(_png(width, height, pixels))


def _write_site_assets(repo: Path, out: Path) -> None:
    dest = out / "assets"
    dest.mkdir(parents=True, exist_ok=True)
    source = repo / "docs" / "site" / "assets"
    if source.is_dir():
        for path in source.iterdir():
            if path.is_file():
                shutil.copy2(path, dest / path.name)
    _write_social_png(
        dest / "social.png",
        width=1200,
        height=630,
        title="Mint",
        subtitle="language · compiler · CLI",
    )
    _write_social_png(
        dest / "apple-touch-icon.png",
        width=180,
        height=180,
        title="M",
        subtitle="",
    )


def _html_name(relative: Path) -> Path:
    if relative.name.lower() == "readme.md":
        return relative.with_name("index.html")
    if relative.suffix.lower() == ".md":
        return relative.with_suffix(".html")
    return relative


def _route_file(route: str) -> Path:
    return Path(route) / "index.html" if route else Path("index.html")


# Site-relative targets must not resolve against the process cwd. Docker
# builds with WORKDIR /src otherwise emit nav links like ../src/index.html.
_SITE_ROOT: ContextVar[Path | None] = ContextVar("mint_site_root", default=None)
_SOFTWARE_VERSION: ContextVar[str] = ContextVar("mint_software_version", default="0.0.0")


def _relpath(from_file: Path, to_file: Path) -> str:
    start = from_file.parent.resolve()
    root = _SITE_ROOT.get()
    if root is not None and not to_file.is_absolute():
        to_file = (root / to_file).resolve()
    return Path(os.path.relpath(to_file, start=start)).as_posix()


def _canonical(route: str) -> str:
    if not route:
        return CANONICAL_SITE_URL
    return CANONICAL_SITE_URL + route.strip("/") + "/"


def _md_to_route() -> dict[str, str]:
    return {source: route for route, source in PUBLIC_ROUTES}


def _rewrite_href(
    target: str,
    *,
    repo: Path,
    source: Path,
    output_file: Path,
) -> str:
    if target.startswith(("http://", "https://", "mailto:", "#")):
        return target
    path, _, frag = target.partition("#")
    if not path:
        return target
    dest_md = (source.parent / path).resolve()
    try:
        rel_md = dest_md.relative_to(repo.resolve())
    except ValueError:
        rewritten = Path(path)
        if rewritten.suffix.lower() == ".md" or rewritten.name.lower() == "readme.md":
            rewritten = _html_name(rewritten)
        href = rewritten.as_posix()
        return f"{href}#{frag}" if frag else href
    posix = rel_md.as_posix()
    route = _md_to_route().get(posix)
    to_file = _route_file(route) if route is not None else _html_name(rel_md)
    href = _relpath(output_file, to_file)
    if frag:
        href = f"{href}#{frag}"
    return href


def _inline(
    text: str,
    *,
    repo: Path,
    source: Path,
    output_file: Path,
) -> str:
    escaped = html.escape(text)

    def autolink(match: re.Match[str]) -> str:
        url = html.unescape(match.group(1))
        safe = html.escape(url, quote=True)
        return f'<a href="{safe}">{html.escape(url)}</a>'

    def link(match: re.Match[str]) -> str:
        label = match.group(1)
        href = _rewrite_href(
            html.unescape(match.group(2)),
            repo=repo,
            source=source,
            output_file=output_file,
        )
        return f'<a href="{html.escape(href, quote=True)}">{label}</a>'

    escaped = _AUTOLINK.sub(autolink, escaped)
    escaped = _LINK.sub(link, escaped)
    escaped = _BOLD.sub(r"<strong>\1</strong>", escaped)
    return _INLINE_CODE.sub(r"<code>\1</code>", escaped)


def _code_panel(source: str, *, lang: str = "", label: str = "") -> str:
    caption = label or lang or "code"
    lang_attr = f' data-lang="{html.escape(lang, quote=True)}"' if lang else ""
    return (
        f'<figure class="code-panel"{lang_attr}>'
        '<figcaption class="code-panel-chrome">'
        f'<span class="code-panel-lang">{html.escape(caption)}</span>'
        "</figcaption>"
        '<pre tabindex="0"><code>'
        f"{html.escape(source)}"
        "</code></pre></figure>"
    )


def _flush_list(kind: str | None, items: list[str], out: list[str]) -> None:
    if not kind or not items:
        items.clear()
        return
    tag = "ul" if kind == "ul" else "ol"
    out.append(f"<{tag}>")
    out.extend(items)
    out.append(f"</{tag}>")
    items.clear()


def markdown_to_html(
    markdown: str,
    *,
    repo: Path,
    source: Path,
    output_file: Path,
) -> str:
    lines = markdown.splitlines()
    body: list[str] = []
    list_kind: str | None = None
    list_items: list[str] = []
    in_fence = False
    fence: list[str] = []
    fence_lang = ""
    fence_label = ""
    para: list[str] = []
    table: list[list[str]] = []

    def inline(text: str) -> str:
        return _inline(text, repo=repo, source=source, output_file=output_file)

    def flush_para() -> None:
        if para:
            body.append("<p>" + " ".join(inline(part) for part in para) + "</p>")
            para.clear()

    def flush_table() -> None:
        if not table:
            return
        header, *rows = table
        body.append("<table><thead><tr>")
        body.extend(f"<th>{inline(cell)}</th>" for cell in header)
        body.append("</tr></thead><tbody>")
        for row in rows:
            body.append("<tr>")
            body.extend(f"<td>{inline(cell)}</td>" for cell in row)
            body.append("</tr>")
        body.append("</tbody></table>")
        table.clear()

    def split_row(line: str) -> list[str]:
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    for raw in lines:
        line = raw.rstrip()
        if in_fence:
            if _FENCE.match(line):
                body.append(_code_panel("\n".join(fence), lang=fence_lang, label=fence_label))
                fence.clear()
                fence_lang = ""
                fence_label = ""
                in_fence = False
            else:
                fence.append(raw)
            continue
        opened = _FENCE.match(line)
        if opened:
            flush_para()
            _flush_list(list_kind, list_items, body)
            list_kind = None
            flush_table()
            in_fence = True
            fence_lang = opened.group(1) or ""
            fence_label = opened.group(2) or ""
            continue
        if not line.strip():
            flush_para()
            _flush_list(list_kind, list_items, body)
            list_kind = None
            flush_table()
            continue
        heading = _HEADING.match(line)
        if heading:
            flush_para()
            _flush_list(list_kind, list_items, body)
            list_kind = None
            flush_table()
            level = len(heading.group(1))
            body.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
            continue
        if _TABLE_ROW.match(line):
            flush_para()
            _flush_list(list_kind, list_items, body)
            list_kind = None
            if _TABLE_SEP.match(line):
                continue
            table.append(split_row(line))
            continue
        if table:
            flush_table()
        unordered = _UL.match(line)
        if unordered:
            flush_para()
            if list_kind != "ul":
                _flush_list(list_kind, list_items, body)
                list_kind = "ul"
            list_items.append(f"<li>{inline(unordered.group(1))}</li>")
            continue
        ordered = _OL.match(line)
        if ordered:
            flush_para()
            if list_kind != "ol":
                _flush_list(list_kind, list_items, body)
                list_kind = "ol"
            list_items.append(f"<li>{inline(ordered.group(2))}</li>")
            continue
        _flush_list(list_kind, list_items, body)
        list_kind = None
        para.append(line.strip())

    if in_fence:
        body.append(_code_panel("\n".join(fence), lang=fence_lang, label=fence_label))
    flush_para()
    _flush_list(list_kind, list_items, body)
    flush_table()
    return "\n".join(body)


def _software_version(repo: Path) -> str:
    pyproject = repo / "pyproject.toml"
    if not pyproject.is_file():
        return "unknown"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def _json_ld(repo: Path) -> str:
    payload = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Mint",
        "alternateName": "specmint",
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Linux, macOS, Windows",
        "softwareVersion": _software_version(repo),
        "softwareRequirements": "Python 3.12",
        "license": "https://www.apache.org/licenses/LICENSE-2.0",
        "url": CANONICAL_SITE_URL,
        "downloadUrl": RELEASES_URL,
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "description": (
            "Standalone specification language with an offline deterministic CLI, "
            "MintIR, and plan-first integrations. Public preview; not production-ready."
        ),
        "creator": {"@type": "Organization", "name": "OpsDevCode", "url": "https://opsdevco.de/"},
    }
    return (
        '<script type="application/ld+json">'
        + json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
        + "</script>"
    )


def _ecosystem_nav_html() -> str:
    items: list[str] = [
        (
            f'<li><a class="ecosystem-nav__link" href="{html.escape(OPSDEVCODE_URL, quote=True)}">'
            "OpsDevCode</a></li>"
        ),
        (
            f'<li><a class="ecosystem-nav__link" '
            f'href="{html.escape(OPSDEVCODE_PRODUCTS_URL, quote=True)}">All products</a></li>'
        ),
    ]
    for url, name in ECOSYSTEM_PRODUCT_SITES:
        attrs = f' class="ecosystem-nav__link" href="{html.escape(url, quote=True)}"'
        if url == MINT_PUBLIC_URL:
            attrs += ' aria-current="page"'
        title = ' title="Mint documentation"' if name == "Mint" else ""
        items.append(f"<li><a{attrs}{title}>{html.escape(name)}</a></li>")
    return (
        '<nav class="ecosystem-nav" aria-label="OpsDevCode ecosystem">'
        '<div class="ecosystem-nav__scroll">'
        f'<ul class="ecosystem-nav__links">{"".join(items)}</ul>'
        "</div></nav>"
    )


def _ecosystem_footer_html() -> str:
    links: list[str] = [
        f'<li><a href="{html.escape(OPSDEVCODE_URL, quote=True)}">OpsDevCode</a></li>',
        (
            f'<li><a href="{html.escape(OPSDEVCODE_PRODUCTS_URL, quote=True)}">'
            "All products</a></li>"
        ),
        f'<li><a href="{html.escape(PRODUCT_URL, quote=True)}">Mint overview</a></li>',
    ]
    for url, name in ECOSYSTEM_PRODUCT_SITES:
        attrs = f' href="{html.escape(url, quote=True)}"'
        if url == MINT_PUBLIC_URL:
            attrs += ' aria-current="page"'
        links.append(f"<li><a{attrs}>{html.escape(name)}</a></li>")
    return (
        '<nav class="footer-ecosystem" aria-label="OpsDevCode ecosystem footer">'
        '<p class="footer-eco-label">Ecosystem</p>'
        f'<ul>{"".join(links)}</ul>'
        "</nav>"
    )


def _current_route(output_file: Path) -> str:
    root = _SITE_ROOT.get()
    path: Path = output_file
    if root is not None:
        try:
            path = output_file.resolve().relative_to(root.resolve())
        except ValueError:
            path = output_file
    posix = path.as_posix()
    if posix in {"index.html", "./index.html"}:
        return ""
    if posix.endswith("/index.html"):
        return posix[: -len("/index.html")]
    return posix.removesuffix(".html")


def _nav_html(output_file: Path) -> str:
    current = _current_route(output_file)
    items: list[str] = []
    for route, label in NAV:
        href = _relpath(output_file, _route_file(route))
        attrs = f' href="{html.escape(href, quote=True)}"'
        if route == current:
            attrs += ' aria-current="page"'
        items.append(f"<a{attrs}>{html.escape(label)}</a>")
    home = html.escape(_relpath(output_file, _route_file("")), quote=True)
    company = html.escape(OPSDEVCODE_URL, quote=True)
    lockup_current = ' aria-current="page"' if current == "" else ""
    return (
        '<header class="site-header"><div class="frame header-inner">'
        f'<a class="lockup" href="{home}" aria-label="Mint home"{lockup_current}>'
        f"{MINT_MARK_SVG}"
        '<span class="lockup-text"><span class="product-name">Mint</span>'
        f'<a class="byline" href="{company}">by OpsDevCode</a></span></a>'
        '<input type="checkbox" id="nav-toggle" class="nav-toggle-input" aria-label="Menu">'
        '<label class="nav-toggle" for="nav-toggle">Menu</label>'
        f'<nav class="nav" aria-label="Mint">{" ".join(items)}</nav>'
        "</div></header>"
    )


def _compose_home_body(body: str, *, output_file: Path) -> str:
    match = _HOME_SAMPLE.search(body)
    if not match:
        return body
    quickstart = html.escape(_relpath(output_file, _route_file("docs/quickstart")), quote=True)
    downloads = html.escape(_relpath(output_file, _route_file("downloads")), quote=True)
    ctas = (
        '<p class="cta-row">'
        f'<a class="cta" href="{quickstart}">Get started</a>'
        f'<a class="cta cta-secondary" href="{downloads}">Downloads</a>'
        "</p>"
    )
    lead = match.group("lead")
    lead = lead.replace("<h1>", '<p class="eyebrow">Language · public preview</p>\n<h1>', 1)
    lead = lead.replace("<p>", '<p class="lede">', 1)
    rest = match.group("rest")
    note_match = re.match(r"\s*(<p>.*?</p>)", rest, flags=re.DOTALL)
    note = ""
    if note_match:
        note = note_match.group(1)
        rest = rest[note_match.end() :]
    return (
        '<div class="hero">'
        f'<div class="hero-copy">{lead}{ctas}</div>'
        f'<div class="hero-sample">{match.group("sample")}{note}</div>'
        "</div>"
        f'<div class="home-rest">{rest}</div>'
    )


def _first_paragraph(markdown: str) -> str:
    parts: list[str] = []
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if not stripped:
            if parts:
                break
            continue
        parts.append(stripped)
    text = " ".join(parts)
    text = _LINK.sub(r"\1", text)
    text = text.replace("**", "").replace("`", "")
    return text[:240]


def page_html(
    *,
    title: str,
    canonical: str,
    description: str,
    body: str,
    output_file: Path,
    json_ld: str | None = None,
    redirect: str | None = None,
    home: bool = False,
    docs_index: bool = False,
) -> str:
    og = html.escape(canonical, quote=True)
    extra = ""
    if redirect:
        extra += (
            f'  <meta http-equiv="refresh" content="0; url={html.escape(redirect, quote=True)}">\n'
        )
    if json_ld:
        extra += f"  {json_ld}\n"
    header = _ecosystem_nav_html() + _nav_html(output_file)
    fallback = html.escape(FALLBACK_SITE_URL, quote=True)
    product = html.escape(PRODUCT_URL, quote=True)
    preview = html.escape(_SOFTWARE_VERSION.get())
    fonts = html.escape(FONTS_HREF, quote=True)
    favicon = html.escape(_relpath(output_file, Path("assets") / "favicon.svg"), quote=True)
    apple = html.escape(_relpath(output_file, Path("assets") / "apple-touch-icon.png"), quote=True)
    social = html.escape(CANONICAL_SITE_URL + "assets/social.png", quote=True)
    main_class = "frame"
    if home:
        main_class = "frame home"
    elif docs_index:
        main_class = "frame docs-index"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description, quote=True)}">
  <link rel="canonical" href="{og}">
  <link rel="alternate" href="{fallback}">
  <link rel="icon" href="{favicon}" type="image/svg+xml">
  <link rel="apple-touch-icon" href="{apple}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="{fonts}">
  <meta name="theme-color" content="#F3EFE6">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(description, quote=True)}">
  <meta property="og:url" content="{og}">
  <meta property="og:type" content="website">
  <meta property="og:image" content="{social}">
  <meta property="og:image:alt" content="Mint language lockup on paper">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{social}">
{extra}  <style>
{SITE_CSS}  </style>
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
{header}
<main id="main" class="{main_class}">
{body}
</main>
<footer class="site-footer">
  <div class="frame">
  <p>Public language preview <code>v{preview}</code> — not production-ready,
  not a customer runtime SKU. No <code>mint apply</code>. Apache-2.0.
  License: <a href="https://github.com/opsdevcode/specmint-language/blob/main/LICENSE">LICENSE</a>.</p>
  {_ecosystem_footer_html()}
  <p>Mint on OpsDevCode: <a href="{product}">opsdevco.de/products/mint</a>.
  Generated fallback: <a href="{fallback}">{FALLBACK_SITE_URL}</a>.</p>
  </div>
</footer>
</body>
</html>
"""


def _title_from_markdown(markdown: str, fallback: str) -> str:
    for line in markdown.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _write_markdown_page(
    source: Path,
    output: Path,
    *,
    repo: Path,
    canonical: str,
    json_ld: str | None = None,
    home: bool = False,
    docs_index: bool = False,
) -> None:
    markdown = source.read_text(encoding="utf-8")
    title = "Mint" if home else _title_from_markdown(markdown, fallback=source.stem)
    description = _first_paragraph(markdown) or title
    body = markdown_to_html(markdown, repo=repo, source=source, output_file=output)
    posix = source.resolve().relative_to(repo.resolve()).as_posix()
    if posix == "docs/site/cli.md":
        body = f"{body}\n{_cli_reference_html(repo)}"
    elif posix == "docs/site/examples.md":
        body = f"{body}\n{_examples_html(repo)}"
    elif posix == "docs/site/compiler.md":
        body = f"{body}\n{_compiler_evidence_html(repo)}"
    elif posix == "docs/site/downloads.md":
        body = f"{body}\n{_releases_html(repo)}"
    if home:
        body = _compose_home_body(body, output_file=output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        page_html(
            title=title,
            canonical=canonical,
            description=description,
            body=body,
            output_file=output,
            json_ld=json_ld,
            home=home,
            docs_index=docs_index,
        ),
        encoding="utf-8",
    )


def _write_redirect(output: Path, *, route: str) -> None:
    href = _relpath(output, _route_file(route))
    canonical = _canonical(route)
    title = "Moved"
    safe_href = html.escape(href, quote=True)
    body = f'<p>Moved to <a href="{safe_href}">{html.escape(canonical)}</a>.</p>'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        page_html(
            title=title,
            canonical=canonical,
            description="This path moved.",
            body=body,
            output_file=output,
            redirect=href,
        ),
        encoding="utf-8",
    )


def _write_robots(out: Path) -> None:
    (out / "robots.txt").write_text(
        "User-agent: *\n"
        "Allow: /\n"
        f"Sitemap: {CANONICAL_SITE_URL}sitemap.xml\n"
        f"Host: mint.opsdevco.de\n",
        encoding="utf-8",
    )


def _write_sitemap(out: Path) -> None:
    urls = "\n".join(
        f"  <url><loc>{html.escape(_canonical(route))}</loc></url>" for route, _ in PUBLIC_ROUTES
    )
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n"
        "</urlset>\n",
        encoding="utf-8",
    )


def _write_404(out: Path) -> None:
    output = out / "404.html"
    body = (
        "<h1>Not found</h1>"
        "<p>That path is not part of the Mint language site. "
        'Start at the <a href="index.html">home page</a> or the '
        '<a href="docs/quickstart/index.html">quickstart</a>.</p>'
    )
    output.write_text(
        page_html(
            title="Not found",
            canonical=CANONICAL_SITE_URL + "404.html",
            description="Mint language site — page not found.",
            body=body,
            output_file=output,
        ),
        encoding="utf-8",
    )


def _version_tag_key(tag: str) -> tuple[int, ...]:
    body = tag[1:] if tag.startswith("v") else tag
    core, _, pre = body.partition("-")
    nums = [int(part) if part.isdigit() else 0 for part in core.split(".")]
    pre_n = 0
    if pre.startswith("alpha."):
        tail = pre.split(".", 1)[1]
        if tail.isdigit():
            pre_n = int(tail)
    return tuple([*nums, pre_n])


def _list_version_tags(repo: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "tag", "-l", "v0.*"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    tags = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return sorted(tags, key=_version_tag_key)[-MAX_TAG_SNAPSHOTS:]


def _write_versions_index(out: Path, *, tags: list[str]) -> None:
    items = [
        '<li><a href="../specification/mint/v0/language.html">'
        "Language specification mint/v0</a></li>"
    ]
    items.extend(
        f'<li><a href="{html.escape(tag, quote=True)}/index.html">'
        f"{html.escape(tag)}</a></li>"
        for tag in tags
    )
    fallback = html.escape(FALLBACK_SITE_URL, quote=True)
    body = (
        "<h1>Versioned Mint docs</h1>\n"
        "<p>Language spec versions live in-tree. Git tags snapshot docs under "
        "<code>/versions/&lt;tag&gt;/</code>. CLI releases remain on GitHub "
        "Releases. This site does not embed a second compiler or analytics.</p>\n"
        "<ul>\n" + "\n".join(items) + "\n</ul>\n"
        f'<p><a href="{html.escape(RELEASES_URL, quote=True)}">GitHub Releases</a> · '
        f'<a href="{fallback}">GitHub Pages fallback</a></p>\n'
    )
    dest = out / "versions" / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        page_html(
            title="Versioned Mint docs",
            canonical=f"{CANONICAL_SITE_URL}versions/",
            description="Versioned Mint language documentation snapshots.",
            body=body,
            output_file=dest,
        ),
        encoding="utf-8",
    )


def _snapshot_tag(repo: Path, tag: str, dest: Path) -> bool:
    archive = subprocess.run(
        [
            "git",
            "archive",
            tag,
            "docs",
            "specification",
            "SECURITY.md",
            "CONTRIBUTING.md",
            "pyproject.toml",
        ],
        cwd=repo,
        capture_output=True,
        check=False,
    )
    if archive.returncode != 0 or not archive.stdout:
        return False
    tmp = Path(tempfile.mkdtemp(prefix="mint-docs-"))
    try:
        extract = subprocess.run(
            ["tar", "-x"],
            cwd=tmp,
            input=archive.stdout,
            check=False,
        )
        if extract.returncode != 0:
            return False
        if not (tmp / "docs" / "index.md").is_file():
            return False
        build_docs_site(tmp, dest, emit_cname=False, include_tag_snapshots=False)
        return True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build_docs_site(
    repo: Path,
    out: Path,
    *,
    emit_cname: bool = False,
    include_tag_snapshots: bool = False,
) -> None:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    root_token = _SITE_ROOT.set(out.resolve())
    version_token = _SOFTWARE_VERSION.set(_software_version(repo))
    try:
        _build_docs_site(
            repo,
            out,
            emit_cname=emit_cname,
            include_tag_snapshots=include_tag_snapshots,
        )
    finally:
        _SOFTWARE_VERSION.reset(version_token)
        _SITE_ROOT.reset(root_token)


def _build_docs_site(
    repo: Path,
    out: Path,
    *,
    emit_cname: bool = False,
    include_tag_snapshots: bool = False,
) -> None:
    (out / ".nojekyll").write_text("", encoding="utf-8")
    json_ld = _json_ld(repo)
    _write_site_assets(repo, out)

    skip_prefixes = ("docs/site/",)

    roots = (repo / "docs", repo / "specification")
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(repo)
            posix = relative.as_posix()
            if posix.startswith(skip_prefixes) or posix == "docs/site/CNAME":
                continue
            dest = out / _html_name(relative)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path.suffix.lower() == ".md":
                canonical = CANONICAL_SITE_URL + _html_name(relative).as_posix()
                route = _md_to_route().get(posix)
                if route is not None:
                    canonical = _canonical(route)
                _write_markdown_page(path, dest, repo=repo, canonical=canonical)
            else:
                shutil.copy2(path, dest)

    for extra in (repo / "SECURITY.md", repo / "CONTRIBUTING.md"):
        if not extra.is_file():
            continue
        dest = out / _html_name(Path(extra.name))
        canonical = CANONICAL_SITE_URL + dest.name
        _write_markdown_page(extra, dest, repo=repo, canonical=canonical)

    for route, source_rel in PUBLIC_ROUTES:
        source = repo / source_rel
        if not source.is_file():
            continue
        dest = out / _route_file(route)
        extra_ld = json_ld if route == "" else None
        _write_markdown_page(
            source,
            dest,
            repo=repo,
            canonical=_canonical(route),
            json_ld=extra_ld,
            home=route == "",
            docs_index=route == "docs",
        )

    for obsolete, route in OBSOLETE_REDIRECTS:
        _write_redirect(out / obsolete, route=route)

    _write_robots(out)
    _write_sitemap(out)
    _write_404(out)

    tags: list[str] = []
    if include_tag_snapshots:
        for tag in _list_version_tags(repo):
            if _snapshot_tag(repo, tag, out / "versions" / tag):
                tags.append(tag)
    _write_versions_index(out, tags=tags)

    if emit_cname:
        shutil.copy2(repo / "docs" / "site" / "CNAME", out / "CNAME")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("site"))
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--cname",
        action="store_true",
        help="Copy docs/site/CNAME into the artifact (only after mint.opsdevco.de returns 200)",
    )
    parser.add_argument(
        "--include-tag-snapshots",
        action="store_true",
        help="Copy docs from recent v0.* git tags into /versions/<tag>/",
    )
    args = parser.parse_args(argv)
    build_docs_site(
        args.repo.resolve(),
        args.out.resolve(),
        emit_cname=args.cname,
        include_tag_snapshots=args.include_tag_snapshots,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
