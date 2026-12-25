"""Issue 187: in YAML a comment in the column of a key, or further left, belongs to the next key."""

from __future__ import annotations

import pytest

from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import delete_symbol

SOURCE = "top:\n  k0:\n    - 1\n    - 1\n  # about k1\n  k1: 1\n# about zed\nzed: 1\n"


@pytest.mark.parametrize(("text", "spans"), [
    (SOURCE, [("top", 1, 6), ("k0", 2, 4), ("k1", 6, 6), ("zed", 8, 8)]),
    ("a: 1\n# about b\nb: 2\n", [("a", 1, 1), ("b", 3, 3)]),
    ("a:\n  x: 1\n\n# loose\n# about b\nb: 2\n", [("a", 1, 2), ("x", 2, 2), ("b", 6, 6)]),
    ("a:\n  - 1\n  # - 2\nb: 2\n", [("a", 1, 3), ("b", 4, 4)]),
    ("a:\n- 1\n# - 2\nb: 2\n", [("a", 1, 3), ("b", 4, 4)]),
    ("a: |\n  text\n  # text\nb: 1\n", [("a", 1, 3), ("b", 4, 4)]),
], ids=["two levels", "a value on the line of the key", "two comments", "a deeper comment", "dashes in the column of the key", "a text"])
def test_the_range_of_a_key(text, spans):
    assert [(n.name, n.line_start, n.line_end) for n in get_ast_map_from_source(text, "a.yaml", "yaml")] == spans


def test_replace_and_delete(tmp_path):
    def no_model(*_args, **_kwargs):
        raise AssertionError("the model must not be called")

    changed = chunked_merge(SOURCE, "  k0:\n    - 9\n    - 1\n", "a.yaml", no_model, language="yaml", replace="top.k0")
    assert changed.merged_code == SOURCE.replace("- 1\n    - 1", "- 9\n    - 1")
    path = tmp_path / "a.yaml"
    path.write_text(SOURCE)
    assert delete_symbol(str(path), "top.k0", "yaml").merged_code == SOURCE.replace("  k0:\n    - 1\n    - 1\n", "")
    assert delete_symbol(str(path), "top", "yaml").merged_code == "# about zed\nzed: 1\n"
