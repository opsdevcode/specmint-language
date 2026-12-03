# Editor

The Mint language server is `mint lsp`. It speaks LSP over **stdio**.
It is not a network service. Publisher id: `opsdevcode.mint-language`.
License: Apache-2.0, matching `editors/vscode/package.json`.

## Compiler reuse

The server calls `parse_mint_text`, `bind_modules`, `compile_program`,
and `format_source`. There is no second parser, resolver, or formatter.
TextMate grammars may color comments, strings, numbers, and keyword
identifiers. They must not implement Mint semantics.

## Features

Diagnostics, completion, hover, go-to-definition, find-references,
document symbols, workspace symbols, and document formatting.

Find References is project-scoped and uses compiler symbol fqids from
`bind_modules`, not same-text search across projects. Formatting is
`mint fmt` (`format_source`). Open documents overlay disk text in
memory. Workspace Trust is required.

## Install from VSIX

Download `mint-language-*.vsix` and `SHA256SUMS` from the newest
[GitHub prerelease](https://github.com/opsdevcode/specmint-language/releases)
(not a `latest` tag). Verify the checksum, then:

- Command Palette → Extensions: Install from VSIX…
- or `code --install-extension mint-language-*.vsix`
- or `cursor --install-extension mint-language-*.vsix`

VS Code Marketplace and Open VSX publication is deferred. GitHub Releases
are the canonical VSIX source. There is no `mint editor install`.

## Out of scope

TCP/socket listeners, telemetry, update checks, credentials, live
state, apply, deploy, marketplace publication.
