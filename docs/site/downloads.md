# Downloads

GitHub Releases are canonical. PyPI mirrors the language wheel bytes.
Marketplace and Open VSX stay deferred. There is no `latest` tag and no
GitHub "latest" release (every Mint release is a prerelease).

```bash
pipx install specmint
# or: uv tool install specmint
mint version
```

The distribution name is `specmint`. The language executable is `mint`.
To pin a build, use a GitHub prerelease tag plus the SHA-256 in that
release's `SHA256SUMS`. See [Install](install.md).

[GitHub Releases](https://github.com/opsdevcode/specmint-language/releases)

Verified language release assets (wheel, sdist, VSIX, `SHA256SUMS`, SPDX
SBOM) are attached to each `v0.*-alpha.*` GitHub prerelease. The names
below are generated from this tree's package version and local `v0.*`
git tags. They are not an install pin. Prefer unpinned
`pipx install specmint` unless you are reproducing a specific tag.

## Editor

Publisher id: `opsdevcode.mint-language`. Download `mint-language-*.vsix`
and `SHA256SUMS` from the newest GitHub prerelease. Verify the checksum,
then Command Palette → Extensions: Install from VSIX…. See
[Editor](editor.md).

## Integrations

`mint-integration-local` and `mint-integration-github` are GitHub Release
assets, not PyPI packages. See [integrations](integrations.md).

## Release policy

See [releases](../releases.md). Humans do not push release tags. Mint remains
an alpha preview: not production-ready, not 1.0.
