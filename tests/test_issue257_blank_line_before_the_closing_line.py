"""Issue 257: `--after` the last member of a class puts no blank line before the line that closes the class."""
import pytest

from fastedit.inference.chunked_merge import chunked_merge


def _no_model(*_, **__):
    raise AssertionError("the merge model was asked")


@pytest.mark.parametrize(("name", "language", "source", "after", "snippet", "expected"), [
    ("A.java", "java", "class A {\n    void a() {}\n}\n", "A.a", "void z() {}", "class A {\n    void a() {}\n\n    void z() {}\n}\n"),
    ("a.ts", "typescript", "class A {\n  a() {}\n}\n", "A.a", "z() {}", "class A {\n  a() {}\n\n  z() {}\n}\n"),
    ("a.rs", "rust", "impl A {\n    fn a() {}\n}\n", "A.a", "fn z() {}", "impl A {\n    fn a() {}\n\n    fn z() {}\n}\n"),
    ("a.rb", "ruby", "class A\n  def a\n    1\n  end\nend\n", "A.a", "def z\n  2\nend", "class A\n  def a\n    1\n  end\n\n  def z\n    2\n  end\nend\n"),
    # A blank line of the file stays, and so does the seam to code that closes nothing.
    ("A.java", "java", "class A {\n    void a() {}\n\n}\n", "A.a", "void z() {}", "class A {\n    void a() {}\n\n    void z() {}\n\n}\n"),
    ("a.py", "python", "class A:\n    def a(self):\n        pass\nx = 1\n", "A.a", "def z(self):\n    pass", "class A:\n    def a(self):\n        pass\n\n    def z(self):\n        pass\n\nx = 1\n"),
])
def test_after_the_last_member(name, language, source, after, snippet, expected):
    for line_end in ("\n", "\r\n"):
        result = chunked_merge(source.replace("\n", line_end), snippet, name, _no_model, language=language, after=after)
        assert result.merged_code == expected.replace("\n", line_end)
