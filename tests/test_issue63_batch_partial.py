"""Issue 63: a batch in which one edit fails validation writes none of them."""

from types import SimpleNamespace

import pytest

from fastedit.inference import chunked_merge as chunked_merge_module
from fastedit.inference.chunked_merge import BatchEdit, batch_chunked_merge

ORIGINAL = "a = 1\nb = 2\n"


def _entry(merged: str, rejected: int):
    return SimpleNamespace(
        merged_code=merged, model_tokens=1, latency_ms=1.0, chunks_rejected=rejected,
        retries=0, chunk_regions=[(1, 1)],
    )


def test_a_failed_edit_beside_a_good_one_is_refused_and_named(tmp_path, monkeypatch):
    results = iter([_entry("a = 10\nb = 2\n", 0), _entry("a = 10\nb = 2\n", 1)])
    monkeypatch.setattr(chunked_merge_module, "chunked_merge", lambda *a, **kw: next(results))
    target = tmp_path / "m.py"
    target.write_text(ORIGINAL)

    with pytest.raises(ValueError, match=r"edit\(s\) 1 of 2"):
        batch_chunked_merge(
            original_code=ORIGINAL,
            edits=[BatchEdit(snippet="a = 10"), BatchEdit(snippet="b = 20")],
            file_path=str(target),
            merge_fn=lambda *a, **kw: None,
            language="python",
        )
