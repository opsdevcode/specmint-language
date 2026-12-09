# opsdevcode.governance.requirements

Compile Mint organization targets to `opsdevcode.governance.requirements/v1`.
Phases `describe`, `validate`, `observe`, `plan`, `verify`, and `evidence`.
`execute` is refused.

```bash
mint integrations check mint-integration.json
mint integrations test --local .
```

Pin inside a project with `integrations/...` under the project directory
(see `examples/projects/opsdevcode-organization-governance`).