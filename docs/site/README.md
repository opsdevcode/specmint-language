# Public language site sources

Pretty routes for `https://mint.opsdevco.de` are built by
`scripts/build_docs_site.py` from these files plus `docs/` and
`specification/`. Chrome (paper/ink tokens, IBM Plex, Mint lockup) and
homepage composition (sample panel, install, footer caveats) live in the
generator so every pretty route and tag snapshot shares one stylesheet.
Ecosystem secondary nav and footer links (OpsDevCode, product directory, sibling
`*.opsdevco.de` hosts) are hardcoded in the generator; no live dependency on other
sites.
CLI tables, example panels, and MintIR digests are generated from
in-tree sources at build time. Do not add analytics.

`CNAME` is prepared here. The Pages workflow does **not** copy it into the
published artifact until `mint.opsdevco.de` answers anonymous HTTP 200.
Emitting `CNAME` early would steal `https://opsdevcode.github.io/specmint-language/`
before DNS exists. Pass `--cname` only after that probe succeeds.

Deployable artifact entrypoint: `website/build.sh` writes `website/artifact/`.
Pull-request CI uploads that tree as the `mint-docs-site` artifact from
`.github/workflows/docs-site.yml`. GitHub Pages remains in `pages.yml`.
