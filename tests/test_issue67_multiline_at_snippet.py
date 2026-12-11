"""Issue 67: a multi-line value starting with @ is text, not a file path."""

import pytest

from fastedit.cli import _resolve_text_arg_with_origin


def test_multiline_decorator_snippet_names_the_way_out(capsys):
    with pytest.raises(SystemExit) as exit_info:
        _resolve_text_arg_with_origin("@decor\ndef f():\n    pass", "--snippet", literal=False)

    assert exit_info.value.code == 1
    assert "--snippet-is-literal" in capsys.readouterr().err
