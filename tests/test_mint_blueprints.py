from __future__ import annotations

import io
import json
from pathlib import Path

from opsdevcode_specmint.mint.adapters.plan import plan_mint_ir
from opsdevcode_specmint.mint.adapters.snapshot import load_snapshot_file
from opsdevcode_specmint.mint.cli import main
from opsdevcode_specmint.mint.compile import SourceUnit, compile_mint, compile_program
from opsdevcode_specmint.mint.conformance import compile_conformance_case, load_conformance_cases
from opsdevcode_specmint.mint.fmt import format_source
from opsdevcode_specmint.mint.project import build_lockfile, load_manifest

_REPO = Path(__file__).resolve().parents[1]
_EXAMPLE = _REPO / "examples" / "projects" / "governed-repos"
_EXPLICIT = _EXAMPLE / "explicit"
_CASES = _REPO / "specification" / "mint" / "v0" / "conformance"
_INSPECT_VALUE_NAMES = ("name", "owner", "visibility", "pull_request_required")
_SNAPSHOT_FILES = ("specmint.json", "specmint-language.json", "specmint-platform.json")


def _run(argv: list[str], *, stdin: str = "") -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    code = main(argv, stdin=io.StringIO(stdin), stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def _handwritten_lines(path: Path) -> int:
    count = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("//"):
            continue
        count += 1
    return count


def _inspect_excerpt(body: dict[str, object]) -> dict[str, object]:
    instances = body["instances"]
    assert isinstance(instances, list)
    first = next(item for item in instances if item["id"] == "specmint")
    assert isinstance(first, dict)
    values = first["values"]
    assert isinstance(values, list)
    by_name = {item["name"]: item for item in values}
    return {
        "blueprint": body["blueprint"],
        "instance": {
            "id": first["id"],
            "source": first["source"],
            "values": [by_name[name] for name in _INSPECT_VALUE_NAMES],
        },
        "schema": body["schema"],
    }


def _snapshot_args(root: Path) -> list[str]:
    args: list[str] = []
    for name in _SNAPSHOT_FILES:
        args.extend(["--snapshot", str(root / "snapshots" / name)])
    return args


def _policy_ops(plan: dict[str, object]) -> list[tuple[object, ...]]:
    composite = plan["plan"]
    assert isinstance(composite, dict)
    rows: list[tuple[object, ...]] = []
    for item in composite["plans"]:
        assert isinstance(item, dict)
        target = item["target"]
        assert isinstance(target, dict)
        for operation in item["operations"]:
            assert isinstance(operation, dict)
            rows.append(
                (
                    target["id"],
                    target["kind"],
                    operation["action"],
                    operation["capability"],
                    operation["desired"],
                    operation["logicalName"],
                    operation["status"],
                )
            )
    return sorted(rows)


def test_v0_programs_without_blueprints_keep_digest() -> None:
    cases = {item.case_id: item for item in load_conformance_cases()}
    result = compile_conformance_case(cases["C030-repo-governance"])
    assert result.ok
    assert result.ir is not None
    expected = json.loads(
        (_CASES / "expected" / "C030-repo-governance.ir.json").read_text(encoding="utf-8")
    )
    assert json.loads(result.ir.canonical_bytes()) == expected


def test_small_blueprint_fmt_stable() -> None:
    source = (_CASES / "programs" / "C053-blueprint-small.mint").read_text(encoding="utf-8")
    formatted = format_source(source)
    assert format_source(formatted) == formatted
    assert compile_mint(formatted).ok


def test_inspect_expansion_names_target_values_and_locations() -> None:
    code, out, err = _run(["inspect", "--project", str(_EXAMPLE), "--expansion", "--locked"])
    assert code == 0, err
    body = json.loads(out)
    assert body["ok"] is True
    assert body["schema"] == "mint.expansion/v0"
    assert body["blueprint"]["name"] == "governed_repo"
    assert body["blueprint"]["source"]["unit"] == "blueprint.mint"
    assert body["blueprint"]["source"]["line"] >= 1
    ids = [item["id"] for item in body["instances"]]
    assert ids == ["specmint", "specmint-language", "specmint-platform"]
    first = body["instances"][0]
    assert first["target"]["kind"] == "repo.github"
    assert first["target"]["config"]["name"] == "specmint"
    assert first["target"]["config"]["visibility"] == "public"
    assert first["source"]["unit"] == "main.mint"
    caps = {item["type"] for item in first["capabilities"]}
    assert caps == {"repo.branch_protection", "repo.settings", "repo.security"}
    by_name = {item["name"]: item for item in first["values"]}
    assert by_name["visibility"]["source"] == "instance"
    assert by_name["visibility"]["bound"]["unit"] == "main.mint"
    assert by_name["owner"]["source"] == "default"
    assert by_name["owner"]["value"] == "opsdevcode"
    assert by_name["owner"]["defined"]["unit"] == "blueprint.mint"
    assert by_name["pull_request_required"]["source"] == "fixed"
    assert by_name["pull_request_required"]["value"] is True
    platform = next(item for item in body["instances"] if item["id"] == "specmint-platform")
    assert platform["target"]["config"]["visibility"] == "private"
    vis = next(item for item in platform["values"] if item["name"] == "visibility")
    assert vis["source"] == "default"


def test_readme_inspect_excerpt_matches_locked_inspect() -> None:
    code, out, err = _run(["inspect", "--project", str(_EXAMPLE), "--expansion", "--locked"])
    assert code == 0, err
    excerpt = _inspect_excerpt(json.loads(out))
    fence = "```json\n" + json.dumps(excerpt, indent=2, sort_keys=True) + "\n```"
    readme = (_EXAMPLE / "README.md").read_text(encoding="utf-8")
    assert fence in readme
    instance = excerpt["instance"]
    assert isinstance(instance, dict)
    values = instance["values"]
    assert isinstance(values, list)
    by_name = {item["name"]: item for item in values}
    assert by_name["name"]["source"] == "instance"
    assert by_name["owner"]["source"] == "default"
    assert by_name["visibility"]["source"] == "instance"
    assert by_name["pull_request_required"]["source"] == "fixed"


def test_shorthand_matches_explicit_policy_and_plan_ops() -> None:
    code, left_out, err = _run(["compile", "--project", str(_EXAMPLE), "--locked"])
    assert code == 0, err
    code, right_out, err = _run(["compile", "--project", str(_EXPLICIT), "--locked"])
    assert code == 0, err
    left = json.loads(left_out)
    right = json.loads(right_out)
    assert left["unit"]["constraints"] == right["unit"]["constraints"]
    assert left["unit"]["capabilities"] == right["unit"]["capabilities"]
    assert left["unit"]["verb"] == right["unit"]["verb"]
    assert left["unit"]["targets"] == right["unit"]["targets"]
    code, left_plan_out, err = _run(
        ["plan", "--project", str(_EXAMPLE), "--locked", *_snapshot_args(_EXAMPLE)]
    )
    assert code == 0, err
    code, right_plan_out, err = _run(
        ["plan", "--project", str(_EXPLICIT), "--locked", *_snapshot_args(_EXPLICIT)]
    )
    assert code == 0, err
    left_plan = json.loads(left_plan_out)
    right_plan = json.loads(right_plan_out)
    assert _policy_ops(left_plan) == _policy_ops(right_plan)
    assert left["module"]["imports"] == ["example.gov"]
    assert right["module"]["imports"] == []
    assert left_plan["provenance"]["irDigest"] != right_plan["provenance"]["irDigest"]
    assert left_plan["provenance"]["irDigest"] == (
        "sha256:3d5a28309e71c04780660c36d8826e4180a54c411d42a6997c2676d26de6d863"
    )
    assert right_plan["provenance"]["irDigest"] == (
        "sha256:6ac587a5b37580dd1f4b28f74778fcd8d50a4393130967c9d871be144aef2de7"
    )


def test_repeated_builds_and_checkout_roots_are_byte_identical() -> None:
    units = (
        SourceUnit("blueprint.mint", (_EXAMPLE / "blueprint.mint").read_text(encoding="utf-8")),
        SourceUnit("main.mint", (_EXAMPLE / "main.mint").read_text(encoding="utf-8")),
    )
    first = compile_program(root="main.mint", units=units)
    second = compile_program(root="main.mint", units=tuple(reversed(units)))
    other_root = compile_program(
        root="main.mint",
        units=(
            SourceUnit("blueprint.mint", units[0].source),
            SourceUnit("main.mint", units[1].source),
        ),
    )
    assert first.ok and second.ok and other_root.ok
    assert first.ir is not None and second.ir is not None and other_root.ir is not None
    assert first.ir.canonical_bytes() == second.ir.canonical_bytes()
    assert first.ir.canonical_bytes() == other_root.ir.canonical_bytes()
    text = first.ir.canonical_bytes().decode()
    assert "/Users" not in text
    assert "/home" not in text
    assert "/tmp" not in text
    assert first.ir.to_canonical_dict()["module"]["rootUnit"] == "main.mint"
    snapshots = tuple(
        load_snapshot_file(path) for path in sorted((_EXAMPLE / "snapshots").glob("*.json"))
    )
    plan_a = plan_mint_ir(first.ir, snapshots=snapshots).canonical_bytes()
    plan_b = plan_mint_ir(second.ir, snapshots=snapshots).canonical_bytes()
    assert plan_a == plan_b


def test_lock_detects_imported_blueprint_and_instance_changes(tmp_path: Path) -> None:
    for item in (_EXAMPLE / "blueprint.mint", _EXAMPLE / "main.mint", _EXAMPLE / "mint.toml"):
        (tmp_path / item.name).write_bytes(item.read_bytes())
    catalogs = tmp_path / "catalogs"
    catalogs.mkdir()
    (catalogs / "v0.json").write_bytes((_EXAMPLE / "catalogs" / "v0.json").read_bytes())
    assert _run(["lock", "--project", str(tmp_path)])[0] == 0
    assert _run(["lock", "--check", "--project", str(tmp_path)])[0] == 0
    blueprint = tmp_path / "blueprint.mint"
    blueprint.write_text(
        blueprint.read_text(encoding="utf-8").replace(
            'owner string = "opsdevcode"', 'owner string = "otherorg"'
        ),
        encoding="utf-8",
    )
    code, out, err = _run(["lock", "--check", "--project", str(tmp_path)])
    assert code == 1
    assert json.loads(err)["code"] == "MINT_LOCK"
    assert "stale" in json.loads(err)["message"]
    blueprint.write_bytes((_EXAMPLE / "blueprint.mint").read_bytes())
    assert _run(["lock", "--project", str(tmp_path)])[0] == 0
    main = tmp_path / "main.mint"
    main.write_text(
        main.read_text(encoding="utf-8").replace('name "specmint"', 'name "specmint-core"', 1),
        encoding="utf-8",
    )
    code, out, err = _run(["lock", "--check", "--project", str(tmp_path)])
    assert code == 1
    assert json.loads(err)["code"] == "MINT_LOCK"
    lock = build_lockfile(load_manifest(tmp_path / "mint.toml"))
    assert {path for path, _digest in lock.units} == {"blueprint.mint", "main.mint"}


def test_apples_to_apples_one_project_three_repos() -> None:
    explicit_mint = _handwritten_lines(_EXPLICIT / "main.mint")
    explicit_setup = _handwritten_lines(_EXPLICIT / "mint.toml")
    blueprint_mint = _handwritten_lines(_EXAMPLE / "blueprint.mint") + _handwritten_lines(
        _EXAMPLE / "main.mint"
    )
    blueprint_setup = _handwritten_lines(_EXAMPLE / "mint.toml")
    assert format_source((_EXPLICIT / "main.mint").read_text(encoding="utf-8")) == (
        _EXPLICIT / "main.mint"
    ).read_text(encoding="utf-8")
    assert explicit_mint == 64
    assert blueprint_mint == 50
    assert explicit_setup == 8
    assert blueprint_setup == 8
    assert explicit_mint + explicit_setup == 72
    assert blueprint_mint + blueprint_setup == 58
    for name in _SNAPSHOT_FILES:
        assert (_EXAMPLE / "snapshots" / name).read_bytes() == (
            _EXPLICIT / "snapshots" / name
        ).read_bytes()
    code, out, err = _run(["lock", "--check", "--project", str(_EXPLICIT)])
    assert code == 0, err
    expected = (_EXPLICIT / "expected" / "mint-ir.json").read_text(encoding="utf-8")
    code, compiled, err = _run(["compile", "--project", str(_EXPLICIT), "--locked"])
    assert code == 0, err
    assert compiled == expected


def test_three_repo_line_count_drops_at_least_half() -> None:
    before_mint = (
        _EXPLICIT / "specmint.mint",
        _EXPLICIT / "specmint-language.mint",
        _EXPLICIT / "specmint-platform.mint",
    )
    before_toml = (
        _EXPLICIT / "specmint.toml",
        _EXPLICIT / "specmint-language.toml",
        _EXPLICIT / "specmint-platform.toml",
    )
    blueprint_lines = _handwritten_lines(_EXAMPLE / "blueprint.mint")
    main_lines = _handwritten_lines(_EXAMPLE / "main.mint")
    mint_before = sum(_handwritten_lines(path) for path in before_mint)
    mint_after = blueprint_lines + main_lines
    setup_before = sum(_handwritten_lines(path) for path in before_toml)
    setup_after = _handwritten_lines(_EXAMPLE / "mint.toml")
    before = mint_before + setup_before
    after = mint_after + setup_after
    header_and_one_instance = 3 + 4
    one_repo_before = _handwritten_lines(before_mint[0]) + _handwritten_lines(before_toml[0])
    one_repo_after = blueprint_lines + header_and_one_instance + setup_after
    two_before = one_repo_before * 2
    two_after = blueprint_lines + 3 + 4 + 4 + setup_after
    assert mint_before >= 90, mint_before
    assert before == 117
    assert after == 58
    assert after < before * 0.5, (before, after, after / before, mint_before, mint_after)
    assert one_repo_after > one_repo_before, (one_repo_before, one_repo_after)
    assert two_after < two_before, (two_before, two_after)
    assert setup_after > 0
    assert setup_before > setup_after


def test_example_plan_uses_three_snapshots() -> None:
    code, out, err = _run(
        [
            "plan",
            "--project",
            str(_EXAMPLE),
            "--locked",
            "--snapshot",
            str(_EXAMPLE / "snapshots" / "specmint.json"),
            "--snapshot",
            str(_EXAMPLE / "snapshots" / "specmint-language.json"),
            "--snapshot",
            str(_EXAMPLE / "snapshots" / "specmint-platform.json"),
        ]
    )
    assert code == 0, err
    body = json.loads(out)
    targets = [item["target"]["id"] for item in body["plan"]["plans"]]
    assert sorted(targets) == ["specmint", "specmint-language", "specmint-platform"]
