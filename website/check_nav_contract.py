#!/usr/bin/env python3
"""Check rendered ecosystem navigation against the vendored snapshot.

No network. The snapshot digest is the contract pin.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

DIGEST = "6e5f2996aa9f835d23e077116642b078b66a033e771e080c43ced0ca02625ff0"
NAV_RE = re.compile(
    r'<nav\b[^>]*aria-label="OpsDevCode ecosystem"[^>]*>(.*?)</nav>',
    re.DOTALL,
)
HREF_RE = re.compile(r'href="([^"]+)"')


def normalize(url: str) -> str:
    if url.startswith("https://") and url.endswith("/"):
        return url[:-1]
    return url


def load_contract(path: Path) -> dict:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != DIGEST:
        raise SystemExit(
            f"nav snapshot digest drift: {path} is sha256:{digest}; "
            f"expected sha256:{DIGEST}. Replace the file from company nav-contract/2026-12-08.1.json."
        )
    data = json.loads(raw)
    if data.get("contract_version") != "2026-12-08.1":
        raise SystemExit(f"nav snapshot version mismatch in {path}: {data.get('contract_version')}")
    ids = [item["id"] for item in data["products"]]
    if ids != ["repave", "overpass", "toll", "dispatch", "mint", "lantern"]:
        raise SystemExit(f"nav snapshot identity mismatch in {path}: {ids}")
    if len(ids) != len(set(ids)):
        raise SystemExit(f"nav snapshot duplicate identities in {path}")
    return data


def check_html(html: str, contract: dict) -> list[str]:
    errors: list[str] = []
    labels = re.findall(r'<nav\b[^>]*aria-label="([^"]+)"', html)
    ecosystem_labels = [label for label in labels if label == "OpsDevCode ecosystem"]
    if len(ecosystem_labels) != 1:
        errors.append(
            "expected exactly one nav labelled 'OpsDevCode ecosystem'; "
            f"found {len(ecosystem_labels)}. Give the footer a distinct label."
        )
    match = NAV_RE.search(html)
    if match is None:
        errors.append('missing <nav aria-label="OpsDevCode ecosystem">')
        return errors
    hrefs = [normalize(href) for href in HREF_RE.findall(match.group(1))]
    if len(hrefs) != len(set(hrefs)):
        errors.append(f"duplicate ecosystem nav URLs: {hrefs}")
    required = [contract["company_url"], contract["products_directory_url"]]
    required.extend(item["site_url"] for item in contract["products"])
    for url in required:
        if hrefs.count(url) != 1:
            errors.append(f"ecosystem nav URL {url} count={hrefs.count(url)}")
    for item in contract["products"]:
        if item["name"] not in match.group(1):
            errors.append(f"missing identity {item['id']} ({item['name']})")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: check_nav_contract.py SNAPSHOT.json INDEX.html", file=sys.stderr)
        return 2
    contract = load_contract(Path(argv[1]))
    html = Path(argv[2]).read_text(encoding="utf-8")
    errors = check_html(html, contract)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print(f"nav contract 2026-12-08.1 ok: {argv[2]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
