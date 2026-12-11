from __future__ import annotations

import sys
from pathlib import Path

import pytest

from fastedit import cli, resource_hub
from fastedit.inference.chunked_merge import chunked_merge


@pytest.mark.parametrize(
    ("file_name", "symbol", "original", "snippet", "expected"),
    [
        (
            "greet.ts",
            "greet",
            "/** old */\nexport function greet() { return \"old\"; }\n",
            "/** new */\nexport function greet() { return \"new\"; }\n",
            "/** new */\nexport function greet() { return \"new\"; }\n",
        ),
        (
            "demo.ex",
            "greet",
            "defmodule Demo do\n  @doc \"old\"\n  @spec greet() :: atom()\n  def greet, do: :old\nend\n",
            "@doc \"new\"\ndef greet, do: :new\n",
            "defmodule Demo do\n  @doc \"new\"\n  @spec greet() :: atom()\n  def greet, do: :new\nend\n",
        ),
        (
            "hello.ts",
            "hello",
            "/** Old doc. */\nfunction hello(): number {\n  return 1;\n}\n",
            "/** New doc. */\nfunction hello(): number {\n  return 3;\n}\n",
            "/** New doc. */\nfunction hello(): number {\n  return 3;\n}\n",
        ),
        (
            "demo.ex",
            "hello",
            "defmodule Demo do\n  @doc \"old\"\n  def hello do :world end\nend\n",
            "  @doc \"new\"\n  def hello do :moon end\n",
            "defmodule Demo do\n  @doc \"new\"\n  def hello do :moon end\nend\n",
        ),
    ],
)
def test_cli_replaces_attached_doc_and_definition_without_model_tokens(
    tmp_path: Path,
    file_name: str,
    symbol: str,
    original: str,
    snippet: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / file_name
    source.write_text(original, encoding="utf-8")
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("FASTEDIT_NO_UPDATE_CHECK", "1")
    monkeypatch.setattr(cli, "_make_backend_with_overrides", _unexpected_model_call)
    monkeypatch.setattr(resource_hub, "acquire_slot", _unexpected_model_call)
    monkeypatch.setattr(
        sys, "argv", ["fastedit", "edit", str(source), "--replace", symbol, "--snippet", snippet, "--snippet-is-literal"]
    )

    cli.main()

    assert source.read_text(encoding="utf-8") == expected
    assert "0 tokens" in capsys.readouterr().out


def test_chunked_merge_refuses_inline_incoming_documentation() -> None:
    original = "export function greet() { return \"old\"; }\n"
    snippet = "/** new */ export function greet() { return \"new\"; }\n"

    with pytest.raises(ValueError, match=r"--lines FROM:TO"):
        chunked_merge(
            original, snippet, "greet.ts", _unexpected_model_call,
            language="typescript", replace="greet",
        )


def test_chunked_merge_replaces_documented_definition_without_model() -> None:
    original = "/** old */\nexport function greet() { return \"old\"; }\n"
    snippet = "/** new */\nexport function greet() { return \"new\"; }\n"

    result = chunked_merge(
        original, snippet, "greet.ts", _unexpected_model_call,
        language="typescript", replace="greet",
    )

    assert result.merged_code == "/** new */\nexport function greet() { return \"new\"; }\n"
    assert result.chunks_rejected == 0


def test_documented_replace_stays_parse_valid_in_an_already_broken_file() -> None:
    broken = "\nfunction broken( {\n"
    original = "/** old */\nexport function greet() { return \"old\"; }\n" + broken
    snippet = "/** new */\nexport function greet() { return \"new\"; }\n"

    result = chunked_merge(
        original, snippet, "greet.ts", _unexpected_model_call,
        language="typescript", replace="greet",
    )

    assert result.merged_code == "/** new */\nexport function greet() { return \"new\"; }\n" + broken
    assert result.parse_valid


def _unexpected_model_call(*_args, **_kwargs):
    raise AssertionError("documentation replacement must not invoke the model")
