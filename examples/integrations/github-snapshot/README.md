# github-snapshot (integrations pilot)

Plan-only `repo.github.plan` reference for **canonical** `mint.repository-snapshot/v0`
handoff. Snapshots are supplied in protocol payloads; there is no GitHub API runner,
no live observe, and no `mint apply`.

This tree is the Track C pilot for OpsDevCode integrations: it aligns the packaged
`mint-integration-github` contract with the same snapshot schema `mint plan --snapshot`
uses for builtin adapters.

## Workflow

**Branch protection planning via integration protocol** with snapshot handoff:

1. Host supplies `snapshot` (canonical JSON) and `desired` (Mint-shaped policy).
2. `observe` returns per-capability status: `satisfied`, `change`, or `unknown`.
3. `plan` emits `rules.ensure` / `required_checks.ensure` operations only when status
   is `change`; empty operations when satisfied; fail closed on `unknown`.

## Layout

```
mint-integration.json
implementation/reference_server.py
fixtures/{observe,plan,verify,evidence}.json
snapshots/{satisfied,proposed-change,unknown-rules}.json
tests/test_snapshot_handoff.py
```

## Conformance

```
mint integrations check examples/integrations/github-snapshot/mint-integration.json
mint integrations test --local examples/integrations/github-snapshot
```

Kit revision: language-core integration harness at repo `main` (Track B kit not
co-merged this turn; no harness edits in this PR).