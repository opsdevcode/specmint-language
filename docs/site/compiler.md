# Compiler

Mint compilation is a pure function of declared unit text, logical unit
ids, the closed catalog, and declared extension identities. Equal
programs (after trivia) produce equal canonical `MintIR` bytes. The
reference pipeline does not open sockets, read environment secrets, call
provider SDKs, or invoke CUE.

Normative sources: [language](../../specification/mint/v0/language.md),
[MintIR](../../specification/mint/v0/ir.md),
[ADR 006](../adr/006-mint-offline-compilation.md).

## Pipeline

```
parse
  → blueprint expansion
  → module graph construction
  → import resolution
  → symbol-table construction
  → reference binding
  → static/type checking
  → catalog binding
  → capability validation
  → MintIR lowering
```

`compile_mint(source)` is the single-unit convenience.
`compile_program(root, units, extensions)` takes declared logical unit
ids only. The compiler does not search the network, registries, parent
directories, home directories, or ambient package paths.

Expected failures are `CompileResult` diagnostics. They are data, not
host HTTP problems.

## Canonical MintIR

`apiVersion` is `mint.opsdevcode.io/v0`. `kind` is `MintIR`. Field order,
comments, unit order, catalog/extension insertion order, and absolute
checkout paths do not change the digest.

```
json.dumps(mapping, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
```

Digest: `sha256:` + lowercase hex of the UTF-8 canonical bytes.

`mint compile` emits that document. `mint inspect PATH` rechecks the
digest. `mint inspect --expansion` prints `mint.expansion/v0`.
There is no second TypeScript compiler in this extract.

## Recorded evidence

The panels below are in-tree fixtures, not illustrations. Trivia (a blank
line after `mint v0`) does not change the digest: `local-marker` and
`minimal` share one recorded `MintIR` digest.
