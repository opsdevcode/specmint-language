from __future__ import annotations

from opsdevcode_specmint.mint.compile import compile_mint


def _program(*, extra: str) -> str:
    return (
        "mint v0\n\n"
        "automation as-local-marker-1 {\n"
        '  owner "platform@opsdevcode.com"\n'
        '  intent "Ensure a sandbox marker exists after an authorized plan"\n'
        "  use local.sandbox.ensure_marker v1alpha1\n"
        "  sandbox fixture-alpha\n"
        "  evidence marker.present\n"
        f"{extra}"
        "  status draft\n"
        "}\n"
    )


def test_allow_mutation_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n  allow mutation\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "allowed mutation" in result.diagnostic.message


def test_require_execute_fails_closed() -> None:
    result = compile_mint(_program(extra="  require execute\n  forbid mutation\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "execute" in result.diagnostic.message


def test_allow_authorization_fails_closed() -> None:
    result = compile_mint(_program(extra="  allow authorization\n  forbid mutation\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "optional authorization" in result.diagnostic.message


def test_allow_execute_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n  allow execute\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "execute" in result.diagnostic.message
    assert "allowed mutation" not in result.diagnostic.message


def test_permit_mutation_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n  permit mutation\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "allowed mutation" in result.diagnostic.message
    assert "unknown field permit" not in result.diagnostic.message


def test_permit_authorization_fails_closed() -> None:
    result = compile_mint(_program(extra="  permit authorization\n  forbid mutation\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "optional authorization" in result.diagnostic.message
    assert "allowed mutation" not in result.diagnostic.message
    assert "unknown field permit" not in result.diagnostic.message


def test_permit_execute_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n  permit execute\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "execute" in result.diagnostic.message
    assert "allowed mutation" not in result.diagnostic.message
    assert "unknown field permit" not in result.diagnostic.message


def test_optional_authorization_fails_closed() -> None:
    result = compile_mint(_program(extra="  optional authorization\n  forbid mutation\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "optional authorization" in result.diagnostic.message
    assert "unknown field optional" not in result.diagnostic.message


def test_optional_execute_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n  optional execute\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "execute" in result.diagnostic.message
    assert "optional authorization" not in result.diagnostic.message
    assert "unknown field optional" not in result.diagnostic.message


def test_optional_mutation_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n  optional mutation\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "allowed mutation" in result.diagnostic.message
    assert "optional authorization" not in result.diagnostic.message
    assert "unknown field optional" not in result.diagnostic.message


def test_forbid_execute_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n  forbid execute\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "execute" in result.diagnostic.message


def test_missing_forbid_fails_closed() -> None:
    result = compile_mint(_program(extra="  require authorization\n"))
    assert result.ok is False
    assert result.diagnostic is not None
    assert result.diagnostic.code == "MINT_PARSE"
    assert "missing forbid" in result.diagnostic.message
