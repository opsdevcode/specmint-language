# Mint public docs site (deployable artifact)

Static HTML for `https://mint.opsdevco.de/` is generated from in-tree sources by
`scripts/build_docs_site.py`. This directory holds the **independently deployable**
build entrypoint for cluster/nginx hosting — not a PyPI wheel and not the GHCR
image.

## Build

```bash
bash website/build.sh
```

Output directory (upload root): `website/artifact/`

Canonical URLs and ecosystem chrome (OpsDevCode, All products, sibling
`*.opsdevco.de` hosts) are baked in at build time.

GitHub Actions workflow `.github/workflows/docs-site.yml` runs the same build on
pull requests, verifies the HTML contract, and uploads the `mint-docs-site`
artifact. GitHub Pages deploy remains in `pages.yml`.