#!/usr/bin/env python3
"""Run the shared conformance kit against downloaded integration Release trees.

Expects assets under --assets-dir like CI:
  mint-integration-local/{SHA256SUMS,mint-integration.json,*.whl}
  mint-integration-github/{...}

Offline after download. Does not publish, pip against PyPI, or execute apply.
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from opsdevcode_specmint.integration.harness import conformance_kit_revision, run_integration_test  # noqa: E402
from opsdevcode_specmint.integration.models import parse_manifest  # noqa: E402
from opsdevcode_specmint.mint.github_distribution import verify_recorded_assets  # noqa: E402


def _layout(asset_dir: Path, work: Path) -> Path:
    wheels = sorted(asset_dir.glob("*.whl"))
    if not wheels:
        raise SystemExit(f"{asset_dir} needs a wheel")
    manifest = asset_dir / "mint-integration.json"
    if not manifest.is_file():
        raise SystemExit(f"{asset_dir} needs mint-integration.json")
    out = work / asset_dir.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "mint-integration.json").write_bytes(manifest.read_bytes())
    impl = out / "implementation"
    impl.mkdir()
    with zipfile.ZipFile(wheels[0]) as archive:
        (impl / "reference_server.py").write_bytes(
            archive.read("implementation/reference_server.py")
        )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets-dir", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, default=Path("/tmp/mint-conformance-work"))
    args = parser.parse_args()
    matches = verify_recorded_assets(args.assets_dir)
    if not matches:
        parser.exit(1, "no github catalog records to verify\n")
    for item in matches:
        print(item.message)
        if not item.ok:
            return 1
    reports: list[dict[str, object]] = []
    for child in sorted(path for path in args.assets_dir.iterdir() if path.is_dir()):
        layout = _layout(child, args.work_dir)
        manifest = parse_manifest(json.loads((layout / "mint-integration.json").read_text()))
        server = layout / "implementation" / "reference_server.py"
        report = run_integration_test(
            [sys.executable, str(server)],
            artifact_bytes=server.read_bytes(),
            identity=manifest.identity,
            version=manifest.version,
        )
        reports.append(report)
        print(json.dumps(report, indent=2, sort_keys=True))
    print(f"kit revision: {conformance_kit_revision()}")
    failed = [item for item in reports if not item.get("ok")]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())