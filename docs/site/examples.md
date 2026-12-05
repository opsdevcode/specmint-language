# Examples

Offline `mint.toml` + `mint.lock` fixtures from `examples/projects/`.
They are not published packages and do not use registries, git clones,
or SDKs. JSON under these trees is catalogs, expected IR, or plan
output — not a preferred spec source.

The ten-minute loop uses `local-marker`. Authoring is Mint.

```bash
mint init mint-quickstart --name mint-quickstart --template local-marker
mint compile --project examples/projects/minimal --locked
mint plan --project examples/projects/local-marker --locked
```

Repository plans need `--snapshot`. Typed blueprints live in
`examples/projects/governed-repos/`. A conversion sample lives in
`examples/legacy-authoring/`.
