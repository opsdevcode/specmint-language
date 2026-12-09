# opsdevcode-organization-governance

Org-wide GitHub governance requirements for OpsDevCode. Compiles to
`opsdevcode.governance.requirements/v1`. No execution.

```bash
mint check --project examples/projects/opsdevcode-organization-governance --locked
PYTHONPATH=src python3 scripts/compile_governance_requirements.py \
  --project examples/projects/opsdevcode-organization-governance \
  --output examples/projects/opsdevcode-organization-governance/compiled/requirements.json
mint integrations test --local examples/integrations/opsdevcode-governance-requirements
```

Structural baseline only: no per-product required status check names on
unrelated repositories. Exceptions must be explicit with owner and expiry.

Security requirements are declarative only (`secret_scanning`,
`push_protection`, `two_factor_required`). They compile into
`opsdevcode.governance.requirements/v1` for observe/plan consumers. Do not
enable organization 2FA from automation without a separate privileged
decision record (`org-ruleset-desired-state` notes live apply policy).