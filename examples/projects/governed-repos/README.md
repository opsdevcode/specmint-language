# governed-repos

Typed blueprint for a real subset of GitHub snapshot planning. The
standard lives in `blueprint.mint`. Three repositories instantiate it
in `main.mint`. Copy-paste baselines are under `explicit/`.

Offline local files only. Not a registry package. No live GitHub, no
`mint apply`.

```
mint compile --project examples/projects/governed-repos --locked
mint inspect --project examples/projects/governed-repos --expansion --locked
mint plan --project examples/projects/governed-repos --locked \
  --snapshot examples/projects/governed-repos/snapshots/specmint.json \
  --snapshot examples/projects/governed-repos/snapshots/specmint-language.json \
  --snapshot examples/projects/governed-repos/snapshots/specmint-platform.json
```

`explicit/combined.mint` is the expanded policy written by hand. The
three `explicit/<repo>.mint` files are the copy-paste three-repo
baseline, including per-repo automation boilerplate.
