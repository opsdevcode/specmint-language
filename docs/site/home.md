# A specification language for what a system should accomplish.

Mint compiles offline to MintIR, binds a realization, and stops at a
plan. The public extract is the `mint` CLI, Integration Protocol v0, a
conformance suite, and a VS Code/Cursor extension.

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

- [Language](language.md)
- [Integrations](integrations.md)
- [Downloads](downloads.md)
- [Community](../community.md)
- [Playground](playground.md)
- [Optional platform](platform.md)
- [Commercial product page](https://opsdevco.de/products/mint)
