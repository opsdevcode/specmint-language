# A specification language with an offline compiler.

Mint compiles declared units to canonical MintIR, binds a realization,
and stops at a plan. The public extract is the `mint` CLI, Integration
Protocol v0, a conformance suite, and a VS Code/Cursor extension.
SpecMint Platform is optional. This site is not a Repave product page.

```mint examples/projects/local-marker/main.mint
mint v0
automation as-local-marker-1 {
  owner "platform@opsdevcode.com"
  intent "Ensure a sandbox marker exists after an authorized plan"
  use local.sandbox.ensure_marker v1alpha1
  sandbox fixture-alpha
  evidence marker.present
  require authorization
  forbid mutation
  status draft
}
```

Planning does not write the sandbox marker. There is no `mint apply`.
Trivia does not change the digest; the compiler page records the MintIR.

## Mint, SpecMint, and product domains

Mint is the language, compiler, CLI, editor, and Integration Protocol.
This repository and this site.

SpecMint Platform is an optional governed runtime
([opsdevcode/specmint-platform](https://github.com/opsdevcode/specmint-platform)).
The hosted SpecMint service stays private. `opsdevcode/specmint` remains
internal.

OpsDevCode product domains (Repave, Overpass, Toll, Dispatch) keep their
own semantics. This extract does not import them. Integrations that
realize Mint capabilities are optional GitHub Release wheels, not a
hosted registry.

## Install

```bash
pipx install specmint
# or: uv tool install specmint
mint version
```

Then the [ten-minute quickstart](../quickstart.md). CLI, wheel, sdist, and
VSIX stay on
[GitHub Releases](https://github.com/opsdevcode/specmint-language/releases).
VS Code Marketplace and Open VSX publication is deferred.

## Continue

- [Get started](../quickstart.md)
- [Install](install.md)
- [Language](language.md)
- [Compiler](compiler.md)
- [Examples](examples.md)
- [CLI](cli.md)
- [Editor](editor.md)
- [Downloads](downloads.md)
- [Direction](../roadmap.md)
- [Community](../community.md)
- [Playground](playground.md)
- [Optional platform](platform.md)
- [Commercial product page](https://opsdevco.de/products/mint)
