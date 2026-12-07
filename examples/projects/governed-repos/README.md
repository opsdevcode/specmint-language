# governed-repos

Typed blueprint for a real subset of GitHub snapshot planning. The
standard lives in `blueprint.mint`. Three repositories instantiate it
in `main.mint`. `explicit/` holds two comparison fixtures:

- `explicit/main.mint` + `explicit/mint.toml` — one explicit project
  with the same three repos (apples-to-apples)
- `explicit/specmint*.mint` + `explicit/specmint*.toml` — three
  copy-paste projects (consolidation + blueprint reuse)

Offline local files only. Not a registry package. No live GitHub, no
`mint apply`.

```
mint compile --project examples/projects/governed-repos --locked
mint inspect --project examples/projects/governed-repos --expansion --locked
mint plan --project examples/projects/governed-repos --locked \
  --snapshot examples/projects/governed-repos/snapshots/specmint.json \
  --snapshot examples/projects/governed-repos/snapshots/specmint-language.json \
  --snapshot examples/projects/governed-repos/snapshots/specmint-platform.json

mint compile --project examples/projects/governed-repos/explicit --locked
mint plan --project examples/projects/governed-repos/explicit --locked \
  --snapshot examples/projects/governed-repos/explicit/snapshots/specmint.json \
  --snapshot examples/projects/governed-repos/explicit/snapshots/specmint-language.json \
  --snapshot examples/projects/governed-repos/explicit/snapshots/specmint-platform.json
```

Counting rules: non-empty, non-`//` lines. Mint source and project
setup (`mint.toml`) are reported separately. Closed catalogs, lockfiles,
expected IR, and snapshot JSON are identical inputs on both sides and
are not counted as handwritten config.

## Apples-to-apples (one 3-repo project vs one 3-repo project)

Same formatting, same counting rules, same snapshot inputs.

| Side | Mint source | Project setup | Total |
| --- | ---: | ---: | ---: |
| Explicit project (`explicit/main.mint` + `explicit/mint.toml`) | 64 | 8 | 72 |
| Blueprint project (`blueprint.mint` + `main.mint` + `mint.toml`) | 50 | 8 | 58 |
| Reduction | 21.9% | 0% | 19.4% |

Blueprint reuse is the 64 → 50 Mint drop. Setup is one `mint.toml` on
both sides.

## Project consolidation + blueprint reuse (original 117 → 58)

This is **not** apples-to-apples. It compares three copy-paste projects
to one blueprint project.

| Case | Lines | Notes |
| --- | ---: | --- |
| Before: 3 copy-paste repos + 3 `mint.toml` | 117 | 90 Mint + 27 manifests |
| After: shared blueprint + 3 instances + 1 `mint.toml` | 58 | 50 Mint + 8 manifest |
| Reduction | 50.4% | Consolidation and blueprint reuse |
| Mint source only | 90 → 50 (44%) | Setup not hidden |
| One repo | 39 → 51 | Blueprint setup costs more |
| Break-even | 2 repos | 78 → 55 |

## Inspect expansion excerpt

Recorded from `mint inspect --project examples/projects/governed-repos --expansion --locked`.
Instance `specmint`: caller-supplied `name` / `visibility`, blueprint
default `owner`, fixed `pull_request_required`. Provenance is `source`
plus `defined` / `bound` locations.

```json
{
  "blueprint": {
    "fqid": "example.gov/blueprint/governed_repo",
    "name": "governed_repo",
    "source": {
      "column": 1,
      "line": 3,
      "unit": "blueprint.mint"
    }
  },
  "instance": {
    "id": "specmint",
    "source": {
      "column": 1,
      "line": 4,
      "unit": "main.mint"
    },
    "values": [
      {
        "bound": {
          "column": 3,
          "line": 5,
          "unit": "main.mint"
        },
        "defined": {
          "column": 3,
          "line": 4,
          "unit": "blueprint.mint"
        },
        "name": "name",
        "source": "instance",
        "type": "string",
        "value": "specmint"
      },
      {
        "defined": {
          "column": 3,
          "line": 5,
          "unit": "blueprint.mint"
        },
        "name": "owner",
        "source": "default",
        "type": "string",
        "value": "opsdevcode"
      },
      {
        "bound": {
          "column": 3,
          "line": 6,
          "unit": "main.mint"
        },
        "defined": {
          "column": 3,
          "line": 6,
          "unit": "blueprint.mint"
        },
        "name": "visibility",
        "source": "instance",
        "type": "string",
        "value": "public"
      },
      {
        "defined": {
          "column": 3,
          "line": 7,
          "unit": "blueprint.mint"
        },
        "name": "pull_request_required",
        "source": "fixed",
        "type": "bool",
        "value": true
      }
    ]
  },
  "schema": "mint.expansion/v0"
}
```

## Equivalence

Locked compile of this blueprint project vs `explicit/` yields the same
`unit.targets`, capabilities, constraints, verb, and plan operations on
the three snapshots. MintIR digest differs
(`sha256:996e53405446d4b528477933ac7e06cab812672eb2023bd47955627bda665106`
vs
`sha256:8e5e811e90616809131044f36d40460588b72108a7a82f51fd6f0dc383c36284`)
because the shorthand still imports the blueprint unit. Digests are not
forced to match.
