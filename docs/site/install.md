# Install

Python 3.12. The distribution name is `specmint`. The language executable
is `mint`. A thin `specmint mint …` alias forwards to the same CLI.

```bash
pipx install specmint
# or: uv tool install specmint
mint version
```

`mint version` prints the language edition and the installed package
version. Do not pin a superseded release in this install path.

## Pin a GitHub Release

When you need a specific build, pin a GitHub prerelease tag and the
artifact SHA-256 from that release's `SHA256SUMS`. There is no `latest`
tag. GitHub's "latest release" endpoint also ignores prereleases, so this
project has no GitHub `latest` release.

[GitHub Releases](https://github.com/opsdevcode/specmint-language/releases)
attach the wheel, sdist, VSIX, `SHA256SUMS`, and SPDX SBOM. PyPI mirrors
the language wheel bytes. Verify checksums before install.

## Editor (optional)

Download `mint-language-*.vsix` and `SHA256SUMS` from the newest GitHub
prerelease. Verify the checksum, then Command Palette → Extensions:
Install from VSIX…, or `code --install-extension` /
`cursor --install-extension`. VS Code Marketplace and Open VSX
publication is deferred. See [Editor](editor.md).

## Does not install

- `mint apply` (unknown command)
- SpecMint Platform (separate environment; both packages expose `mint`)
- `mint-integration-local` or `mint-integration-github` from PyPI
- a hosted registry client or live provider SDK
