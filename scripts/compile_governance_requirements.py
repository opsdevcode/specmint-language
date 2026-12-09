#!/usr/bin/env python3
"""Compile a Mint governance project to opsdevcode.governance.requirements/v1 JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from opsdevcode_specmint.governance.requirements import compile_requirements_from_mint_ir
from opsdevcode_specmint.mint.project import discover_manifest, load_manifest, load_project_units
from opsdevcode_specmint.mint.compile import compile_program


def _canonical_bytes(document: dict[str, object]) -> bytes:
    return (
        json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    ).encode("utf-8")


def compile_project(project_dir: Path) -> dict[str, object]:
    manifest_path = discover_manifest(project_dir)
    manifest = load_manifest(manifest_path)
    program = load_project_units(manifest)
    result = compile_program(root=program.root, units=program.units, extensions=program.extensions)
    if not result.ok or result.ir is None:
        message = "compile failed"
        if result.diagnostic is not None:
            message = result.diagnostic.message
        raise SystemExit(message)
    ir_document = json.loads(result.ir.canonical_bytes().decode("utf-8"))
    return compile_requirements_from_mint_ir(ir_document)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        type=Path,
        required=True,
        help="Mint project directory containing mint.toml",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Path for compiled opsdevcode.governance.requirements/v1 JSON",
    )
    args = parser.parse_args(argv)
    project = args.project.resolve()
    document = compile_project(project)
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(_canonical_bytes(document))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())