# Mint v0 conformance

Single-file cases are `programs/C*.mint`. Multi-file cases are
`programs/C*/` with `graph.json` listing logical unit ids and optional
extensions. Expected artifacts are `expected/Cxxx-name.ir.json` or
`.diag.json`.

Passing the suite does not mean production-ready.

Classic C001–C021 remain. C022–C052 cover modules, references,
extensions, cross-platform capability families, and fail-closed
duplicate, qualified, and incompatible cases. C053–C060 fail closed on
missing `forbid mutation`, `allow mutation`, `require execute`,
`forbid execute`, `allow authorization`, `allow execute`,
`permit mutation`, and `optional authorization`. `permit` is an `allow`
synonym; `optional` is an optional-authorization synonym. Both inspect
the following token so execute is not reported as allowed mutation or
optional authorization.
