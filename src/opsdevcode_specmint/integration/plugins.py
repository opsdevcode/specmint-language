"""Resolve integration plugin argv. Explicit PATH or module path only."""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from opsdevcode_specmint.integration.models import IntegrationManifest


@dataclass(frozen=True, slots=True)
class PluginResolveFailure(Exception):
    code: str
    message: str
    executable: str
    runtime: str
    identity: str
    integration_version: str
    hint: str

    def diagnostic_snapshot(self) -> dict[str, str]:
        return {
            "executable": self.executable,
            "hint": self.hint,
            "identity": self.identity,
            "runtime": self.runtime,
            "version": self.integration_version,
        }


def resolve_plugin_argv(
    manifest: IntegrationManifest,
    *,
    module_path: Path | None = None,
    search_path: tuple[str, ...] = (),
) -> list[str]:
    impl = manifest.document.get("implementation")
    if not isinstance(impl, dict):
        raise PluginResolveFailure(
            code="MINT_INTEGRATION",
            message=(
                f"integration {manifest.identity} is missing implementation.runtime and executable"
            ),
            executable="",
            runtime="",
            identity=manifest.identity,
            integration_version=manifest.version,
            hint="mint-integration.json must declare implementation.executable",
        )
    executable = str(impl.get("executable", "")).strip()
    runtime = str(impl.get("runtime", "")).strip()
    if not executable or not runtime:
        raise PluginResolveFailure(
            code="MINT_INTEGRATION",
            message=f"integration {manifest.identity} needs implementation.executable and runtime",
            executable=executable,
            runtime=runtime,
            identity=manifest.identity,
            integration_version=manifest.version,
            hint="set implementation.executable to the release wheel console script name",
        )
    path_value = os.pathsep.join(search_path) if search_path else None
    found = shutil.which(executable, path=path_value)
    if found:
        return [found]
    if module_path is not None and module_path.is_file() and runtime.startswith("python"):
        return [sys.executable, str(module_path)]
    hint = (
        f"pip install --no-index the GitHub Release wheel for {manifest.identity} "
        f"({manifest.version}) so {executable} is on PATH"
    )
    raise PluginResolveFailure(
        code="MINT_INTEGRATION",
        message=(
            f"integration plugin {executable} is not on PATH for {manifest.identity} "
            f"{manifest.version}"
        ),
        executable=executable,
        runtime=runtime,
        identity=manifest.identity,
        integration_version=manifest.version,
        hint=hint,
    )
