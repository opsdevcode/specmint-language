# ADR 022: Typed blueprints on edition v0

**Status:** Accepted
**Date:** 2026-12-05

## Decision

A team may declare a repository standard once as a `blueprint` and
instantiate it with `instance` in a few lines per repository. The
working term is **blueprint**. Syntax is additive on language edition
`v0` (and compatibility edition `v1alpha1`). Existing v0 programs that
do not use the new declarations keep the same parse and `MintIR`
digest.

A new edition was rejected: public preview already treats `v0` as
changeable before 1.0, expansion reuses catalog / IR / planner, and
splitting editions would not preserve standalone offline compilation.

Blueprints are not packages, remote fetches, inheritance, or
evaluation. Inputs are `string` / `int` / `bool` literals with optional
defaults. `fixed` values cannot be overridden. Instances exist only in
the root unit. Expansion substitutes into one target, copies the
blueprint automation, and rewrites `apply` to instance ids. Inspect
`mint.expansion/v0` shows target, capabilities, effective values,
source (`instance` / `default` / `fixed`), and locations at definition
and call sites.

## Consequences

- Fail closed on missing/unknown inputs, types, duplicate instances,
  recursion/nested instances, mixed policy, unsupported capability
  routes, and fixed-policy overrides.
- Shorthand vs explicit equivalence is proven on policy and plan
  operations for the same snapshots, not on `MintIR` bytes when the
  shorthand still imports the blueprint unit. Line-count claims split
  apples-to-apples (one 3-repo explicit project vs one blueprint
  project) from project consolidation plus blueprint reuse
  (three copy-paste projects vs one blueprint project).
- Lock hashes declared unit text. Changing an imported blueprint or an
  instance binding changes the unit digest and `irDigest` where
  `mint.lock/v0` already promises that.
- No `mint apply`, live provider, hosted registry, or infra.
