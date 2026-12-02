from fastedit.inference.doc_prefix import plan_doc_replacement


def test_replaces_top_level_typescript_jsdoc() -> None:
    original = "/** old */\nfunction greet() {\n  return \"old\";\n}\n"
    snippet = "/** new */\nfunction greet() {\n  return \"new\";\n}\n"

    replacement = plan_doc_replacement(original, snippet, 2, "typescript")

    assert replacement is not None
    assert replacement.snippet == "function greet() {\n  return \"new\";\n}\n"
    merged = replacement.old_prefix + replacement.snippet
    assert replacement.apply(merged) == "/** new */\n" + replacement.snippet


def test_replaces_typescript_nested_method_jsdoc() -> None:
    original = (
        "class Greeter {\n"
        "  /** old */\n"
        "  greet() {\n"
        "    return \"old\";\n"
        "  }\n"
        "}\n"
    )
    snippet = (
        "  /** new */\n"
        "  greet() {\n"
        "    return \"new\";\n"
        "  }\n"
    )

    replacement = plan_doc_replacement(original, snippet, 3, "typescript")

    assert replacement is not None
    assert replacement.snippet == "  greet() {\n    return \"new\";\n  }\n"
    assert replacement.apply(replacement.old_prefix + replacement.snippet + "}\n") == (
        "class Greeter {\n  /** new */\n  greet() {\n    return \"new\";\n  }\n}\n"
    )


def test_replaces_elixir_doc_and_preserves_intervening_spec() -> None:
    original = (
        "defmodule Sample do\n"
        "  @doc \"old\"\n"
        "  @spec greet(integer()) :: integer()\n"
        "  def greet(value), do: value\n"
        "end\n"
    )
    snippet = "  @doc \"new\"\n  def greet(value), do: value\n"

    replacement = plan_doc_replacement(original, snippet, 4, "elixir")

    assert replacement is not None
    assert replacement.snippet == "  def greet(value), do: value\n"
    assert replacement.apply(replacement.old_prefix + replacement.snippet) == (
        "defmodule Sample do\n"
        "  @doc \"new\"\n"
        "  @spec greet(integer()) :: integer()\n"
        "  def greet(value), do: value\n"
    )


def test_returns_none_when_snippet_has_no_new_doc() -> None:
    original = "/** old */\nfunction greet() {}\n"

    assert plan_doc_replacement(original, "function greet() {}\n", 2, "typescript") is None


def test_refuses_multiple_adjoining_old_docs() -> None:
    original = "/** old one */\n/** old two */\nfunction greet() {}\n"
    snippet = "/** new */\nfunction greet() {}\n"

    try:
        plan_doc_replacement(original, snippet, 3, "typescript")
    except ValueError as exc:
        assert "--lines FROM:TO" in str(exc)
    else:
        raise AssertionError("competing adjoining doc comments must be refused")


def test_leaves_unrelated_plain_comments_untouched() -> None:
    original = "// ordinary note\nfunction greet() {}\n"
    snippet = "/** new */\nfunction greet() {}\n"

    assert plan_doc_replacement(original, snippet, 2, "typescript") is None


def test_refuses_multiple_adjoining_snippet_docs() -> None:
    original = "/** old */\nfunction greet() {}\n"
    snippet = "/** first */\n/** second */\nfunction greet() {}\n"

    try:
        plan_doc_replacement(original, snippet, 2, "typescript")
    except ValueError as exc:
        assert "--lines FROM:TO" in str(exc)
    else:
        raise AssertionError("competing snippet docs must be refused")

def test_returns_none_for_detached_elixir_annotation_without_doc() -> None:
    original = (
        "defmodule Sample do\n"
        "  @spec greet(integer()) :: integer()\n"
        "\n"
        "  def greet(value), do: value\n"
        "end\n"
    )
    snippet = "  @doc \"new\"\n  def greet(value), do: value\n"

    assert plan_doc_replacement(original, snippet, 4, "elixir") is None


def test_ignores_older_detached_doc_above_attached_doc() -> None:
    original = (
        "/** older detached */\n"
        "\n"
        "/** attached old */\n"
        "function greet() {}\n"
    )
    snippet = "/** new */\nfunction greet() {}\n"

    replacement = plan_doc_replacement(original, snippet, 4, "typescript")

    assert replacement is not None
    assert replacement.new_prefix.startswith("/** older detached */\n\n/** new */\n")
    assert replacement.snippet == "function greet() {}\n"



def test_refuses_inline_incoming_doc() -> None:
    original = "function greet() {}\n"
    snippet = "/** New */ function greet() {}\n"
    try:
        plan_doc_replacement(original, snippet, 1, "typescript")
    except ValueError as exc:
        assert "--lines FROM:TO" in str(exc)
    else:
        raise AssertionError("inline documentation must be refused")


def test_refuses_misindented_adjacent_old_doc() -> None:
    original = "namespace N {\n/** Old */\n\tfunction greet() {}\n}\n"
    snippet = "/** New */\n\tfunction greet() {}\n"
    try:
        plan_doc_replacement(original, snippet, 3, "typescript")
    except ValueError as exc:
        assert "--lines FROM:TO" in str(exc)
    else:
        raise AssertionError("ambiguous old documentation must be refused")


def test_elixir_preserves_matching_doc_prefix_without_duplication() -> None:
    original = "defmodule Demo do\n  @doc \"same\"\n  @spec greet() :: atom()\n  def greet, do: :old\nend\n"
    snippet = "@doc \"same\"\ndef greet, do: :new\n"

    replacement = plan_doc_replacement(original, snippet, 4, "elixir")

    assert replacement is not None
    assert replacement.old_prefix == replacement.new_prefix
    assert replacement.snippet == "def greet, do: :new\n"

def test_requires_definition_contiguous_with_incoming_doc() -> None:
    original = "/** old */\nfunction greet() {}\n"
    snippets = (
        "/** new */\n// note\n",
        "/** new */\n\nfunction greet() {}\n",
        "/** new */\n// note\nfunction greet() {}\n",
        "/** new */\nif (true) { function greet() {} }\n",
        "/** new */\n{ function greet() {} }\n",
    )

    for snippet in snippets:
        try:
            plan_doc_replacement(original, snippet, 2, "typescript")
        except ValueError as exc:
            assert "--lines FROM:TO" in str(exc)
        else:
            raise AssertionError(f"detached documentation must be refused: {snippet!r}")
