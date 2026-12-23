"""Guard invariant: the `replace=X` extras check distinguishes methods from fields.

When `replace="ClassName"` is used with a snippet that contains the full class
body, the guard at chunked_merge.py must:

  - PASS silently when the snippet contains only fields/variables (no silent-
    deletion risk — a full-class direct swap is the intended operation).
  - write a snippet with methods too, and name a field it leaves out. It is
    refused only when more methods are missing than new (issues 106 and 111).

These tests pin both halves of the invariant across Python, Java, Rust, and
TypeScript so future changes to the guard can't regress one half in favor of
the other.
"""

from __future__ import annotations

from fastedit.inference.chunked_merge import chunked_merge


def _no_model(*_args, **_kwargs):
    raise AssertionError("merge_fn must not be called on the field-only path")


class _FakeModelResult:
    """Minimal stand-in for the engine's MergeResult."""

    def __init__(self, merged_code):
        self.merged_code = merged_code
        self.tokens_generated = 9
        self.latency_ms = 1.0
        self.parse_valid = True


def _model_returns_original(code, snippet, language):
    """Fallback model stand-in: records the call, leaves the code intact."""
    _model_returns_original.called = True
    return _FakeModelResult(code)


_model_returns_original.called = False


# ---------------------------------------------------------------------------
# Python
# ---------------------------------------------------------------------------

PY_ORIGINAL = '''\
class Cache:
    size = 10
'''

PY_FIELD_ONLY_SNIPPET = '''\
class Cache:
    size = 100
'''

PY_METHODS_SNIPPET = '''\
class Cache:
    def get(self, k):
        return None

    def set(self, k, v):
        pass
'''


def test_python_field_only_does_not_fire_guard(tmp_path):
    """Python: class with only a field value change must not raise."""
    file_path = tmp_path / "cache.py"
    file_path.write_text(PY_ORIGINAL)
    # Should not raise — this is a direct swap case.
    chunked_merge(
        original_code=PY_ORIGINAL,
        snippet=PY_FIELD_ONLY_SNIPPET,
        file_path=str(file_path),
        merge_fn=_no_model,
        language="python",
        replace="Cache",
    )


def test_python_class_with_methods_is_written_and_the_lost_field_named(tmp_path):
    """Issue 111 replaces decision #51 (TRDD-DNPINT3Q), which refused every such snippet."""
    file_path = tmp_path / "cache.py"
    file_path.write_text(PY_ORIGINAL)
    result = chunked_merge(
        original_code=PY_ORIGINAL,
        snippet=PY_METHODS_SNIPPET,
        file_path=str(file_path),
        merge_fn=_no_model,
        language="python",
        replace="Cache",
    )
    assert result.merged_code == PY_METHODS_SNIPPET
    assert "changed or removed: 'size = 10'" in result.note


# ---------------------------------------------------------------------------
# Java
# ---------------------------------------------------------------------------

JAVA_ORIGINAL = """\
public class Cache {
    private int size = 10;
}
"""

JAVA_FIELD_ONLY_SNIPPET = """\
public class Cache {
    private int size = 100;
}
"""

JAVA_METHODS_SNIPPET = """\
public class Cache {
    public int get() { return 0; }

    public void set(int v) {}
}
"""


def test_java_field_only_does_not_fire_guard(tmp_path):
    """UPDATED (preserve-by-default, Step 2): the invariant under test — the
    extras guard must NOT fire for a field-only snippet — is unchanged and
    still holds. The merge itself now declines on the deterministic path:
    ``private int size = 100;`` shares only its assignment LHS with the
    preserved ``private int size = 10;`` (an ambiguous rewrite, item 6), so
    the edit falls through to the model instead of silently replacing the
    gap. The methods-half sibling below still asserts the guard fires."""
    file_path = tmp_path / "Cache.java"
    file_path.write_text(JAVA_ORIGINAL)
    _model_returns_original.called = False
    chunked_merge(
        original_code=JAVA_ORIGINAL,
        snippet=JAVA_FIELD_ONLY_SNIPPET,
        file_path=str(file_path),
        merge_fn=_model_returns_original,
        language="java",
        replace="Cache",
    )
    assert _model_returns_original.called, (
        "field-only rewrite must decline deterministically and reach the "
        "model without ever raising the extras-guard ValueError"
    )


def test_java_class_with_methods_keeps_the_field_it_leaves_out(tmp_path):
    """Issue 111 replaces decision #51 (TRDD-DNPINT3Q), which refused every such snippet."""
    file_path = tmp_path / "Cache.java"
    file_path.write_text(JAVA_ORIGINAL)
    result = chunked_merge(
        original_code=JAVA_ORIGINAL,
        snippet=JAVA_METHODS_SNIPPET,
        file_path=str(file_path),
        merge_fn=_no_model,
        language="java",
        replace="Cache",
    )
    lines = result.merged_code.splitlines()
    assert "    private int size = 10;" in lines
    assert set(JAVA_METHODS_SNIPPET.splitlines()) <= set(lines)


# ---------------------------------------------------------------------------
# Rust
# ---------------------------------------------------------------------------

RUST_ORIGINAL = """\
struct Cache {
    size: i32,
}
"""

RUST_FIELD_ONLY_SNIPPET = """\
struct Cache {
    size: u64,
}
"""

RUST_METHODS_SNIPPET = """\
impl Cache {
    fn get(&self) -> i32 { 0 }
    fn set(&mut self, v: i32) {}
}
"""


def test_rust_field_only_does_not_fire_guard(tmp_path):
    file_path = tmp_path / "cache.rs"
    file_path.write_text(RUST_ORIGINAL)
    chunked_merge(
        original_code=RUST_ORIGINAL,
        snippet=RUST_FIELD_ONLY_SNIPPET,
        file_path=str(file_path),
        merge_fn=_no_model,
        language="rust",
        replace="Cache",
    )


# ---------------------------------------------------------------------------
# TypeScript
# ---------------------------------------------------------------------------

TS_ORIGINAL = """\
class Cache {
    size: number = 10;
}
"""

TS_FIELD_ONLY_SNIPPET = """\
class Cache {
    size: number = 100;
}
"""

TS_METHODS_SNIPPET = """\
class Cache {
    get(k: string): string { return ""; }

    set(k: string, v: string): void {}
}
"""


def test_typescript_field_only_does_not_fire_guard(tmp_path):
    """UPDATED (B3): the invariant under test — the extras guard must NOT
    fire for a field-only snippet — is unchanged and still holds, and the
    model is never called.

    B3 fixed the direct-swap gate's snippet parser to consult fastedit's
    own in-memory resolver first (the authoritative map, B26 rationale)
    instead of the tldr daemon, whose TypeScript extractor reported nothing
    for this snippet. The parse now sees exactly one top-level definition
    named ``Cache`` (the grammar does not surface class properties as
    symbols), so a COMPLETE class re-definition deterministically swaps via
    the direct-swap path — the same contract the Rust sibling above pins.
    Nothing is silently deleted: the snippet restates every member of the
    original class."""
    file_path = tmp_path / "cache.ts"
    file_path.write_text(TS_ORIGINAL)
    _model_returns_original.called = False
    result = chunked_merge(
        original_code=TS_ORIGINAL,
        snippet=TS_FIELD_ONLY_SNIPPET,
        file_path=str(file_path),
        merge_fn=_model_returns_original,
        language="typescript",
        replace="Cache",
    )
    assert not _model_returns_original.called, (
        "a complete field-only class re-definition must land on the "
        "deterministic direct-swap path without raising the extras-guard "
        "ValueError"
    )
    assert result.model_tokens == 0
    assert result.merged_code == TS_FIELD_ONLY_SNIPPET


def test_typescript_class_with_methods_keeps_the_field_it_leaves_out(tmp_path):
    """Issue 111 replaces decision #51 (TRDD-DNPINT3Q), which refused every such snippet."""
    file_path = tmp_path / "cache.ts"
    file_path.write_text(TS_ORIGINAL)
    result = chunked_merge(
        original_code=TS_ORIGINAL,
        snippet=TS_METHODS_SNIPPET,
        file_path=str(file_path),
        merge_fn=_no_model,
        language="typescript",
        replace="Cache",
    )
    lines = result.merged_code.splitlines()
    assert "    size: number = 10;" in lines
    assert set(TS_METHODS_SNIPPET.splitlines()) <= set(lines)
