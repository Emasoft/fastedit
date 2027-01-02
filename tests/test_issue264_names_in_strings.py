"""Issue 264: rename changes the uses of a name that a string expands, and no plain text."""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.rename import RenameAnalysisError, do_rename_ast
from fastedit.inference.rename_check import uses_in_strings

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")


def _renamed(tmp_path, file, text, new="zz", old="a"):
    path = tmp_path / file
    path.write_bytes(text.encode("utf-8"))
    return do_rename_ast(path, old, new, strict=True)


@pytest.fixture(autouse=True)
def _backups(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))


def _cli(*arguments):
    command = [sys.executable, "-m", "fastedit", *map(str, arguments)]
    done = subprocess.run(command, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
    return done.returncode, done.stdout + done.stderr


# Each `@` is a use of the renamed name.
EXPANDED = {
    "bash": ("a.sh", '@=1\necho "$@" "${@}" "x ${@:-y} $(echo $@)" "$((@+2))"\n'),
    "bash-heredoc": ("a.sh", '@=1\ncat <<END\nv $@ ${@}\nEND\ncat <<-END\n\tv\n\t${@} $@\n\tEND\n'),
    "bash-call": ("a.sh", '@() { echo 1; }\nx="$(@)" y="`@`"\n'),
    "ruby": ("a.rb", '@ = 1\nputs "v #{@}", %Q{#{@}}, %W[#{@}]\nx = <<~H\n  #{@} #{h[@: 1]}\nH\n'),
    "php": ("a.php", '<?php\n$@ = 1;\necho "v $@", "{$@}", "${@}", "$@[0] $x->@ {$x->@}";\n$h = <<<X\n$@ {$@}\nX;\n'),
    "php-call": ("a.php", '<?php\nfunction @() { return 1; }\necho "v {$x->@()}";\n'),
    "kotlin": ("a.kt", 'fun f() {\n    val @ = 1\n    println("v ${@}")\n    println("""t $@ ${@}""")\n}\n'),
    "scala": ("A.scala", 'object A {\n  val @ = 1\n  println(s"v $@ ${@}")\n  println(s"""t $@""")\n}\n'),
    "swift": ("a.swift", 'let @ = 1\nprint("v \\(@)")\nprint(#"v \\#(@)"#)\n'),
    "swift-multiline": ("a.swift", 'let @ = 1\nprint("""\nv \\(@) x\n""")\nprint(#"""\n\\#(@)\n"""#)\n'),
    "c_sharp": ("a.cs", 'class C {\n  void F() {\n    var @ = 1;\n    var s = $"v {@} {@:D2}" + $@"{@}";\n  }\n}\n'),
    "java": ("A.java", 'class A {\n  void f() {\n    int @ = 1;\n    String s = STR."v \\{@}";\n  }\n}\n'),
    "elixir": ("a.ex", 'defmodule M do\n  def f do\n    @ = 1\n    IO.puts("v #{@}")\n    """\n    #{@}\n    """\n  end\nend\n'),
    "bash-here-string": ("a.sh", '@=1\ncat <<< $@\ncat <<< "$@ x"\n'),
}


def _filled(text, name):
    # `$@"` is the verbatim string of C#, not a use.
    return text.replace('$@"', "\0").replace("@", name).replace("\0", '$@"')


@pytest.mark.parametrize("case", EXPANDED)
def test_the_uses_in_a_string_are_renamed_and_counted(tmp_path, case):
    file, text = EXPANDED[case]
    uses = _filled(text, "\1").count("\1")
    assert _renamed(tmp_path, file, _filled(text, "a")) == (_filled(text, "zz"), uses, 0)


@pytest.mark.parametrize("file,text", [
    ("a.py", 'a = 1\nprint(f"v {a} {a!r} {a:>3} {a=}")\n'),
    ("a.js", "const a = 1;\nconsole.log(`v ${a} ${`${a}`}`);\n"),
])
def test_a_use_that_the_search_reports_is_counted_once(tmp_path, file, text):
    uses = text.count("{a") + 1
    assert _renamed(tmp_path, file, text) == (text.replace("{a", "{zz").replace("a = 1", "zz = 1"), uses, 0)


# `@` stays here, `&` is renamed.
PLAIN = {
    "bash": ("a.sh", "&=1\necho '$@' \"@\" \"\\$@\" \"${x:-@} $(echo '$@') $(echo @ x)\" \"$&\"\ncat <<'Q'\n$@\nQ\ncat <<\\R\n${@}\nR\n"),
    "ruby": ("a.rb", '& = 1\nputs \'#{@}\', "@", "\\#{@}", "#{\'@\'} #{:@}", %w[#{@}], "#{&}"\nx = <<~\'H\'\n#{@}\nH\n'),
    "php": ("a.php", '<?php\n$& = 1;\necho \'$@\', "@", "\\$@", "$x[@] $&";\n$n = <<<\'Y\'\n$@\nY;\n'),
    "scala": ("A.scala", 'object A {\n  val & = 1\n  println("$@")\n  println(s"$$@ $&")\n}\n'),
    "c_sharp": ("a.cs", 'class C {\n  void F() {\n    var & = 1;\n    var s = "{@}" + $"{{@}} {&}";\n  }\n}\n'),
    "swift": ("a.swift", 'let & = 1\nprint("\\\\(@) \\(&)")\n'),
    "elixir": ("a.ex", '& = 1\nx = ~S(#{@})\ny = "\\#{@} #{&}"\n'),
    "kotlin": ("a.kt", 'val & = 1\nval x = "@ \\$@ ${&}"\n'),
    "rust": ("a.rs", 'fn f() {\n    let & = 1;\n    let s = "{@}";\n    println!("{{@}} @ {}", &);\n}\n'),
    "bash-pid-and-after-arithmetic": ("a.sh", '&=1\necho "$$@ $& $(( (&) * 2 )) of @"\n'),
    "bash-literal-in-a-substitution": ("a.sh", '&=1\nm="$(cat <<\\E\nuses $@\nE\n) $(echo $\'$@\') $&"\n'),
    "bash-closing-backtick": ("a.sh", '&() { :; }\nx="`date` @"\n'),
    "kotlin-comment": ("a.kt", 'val & = 1\nval x = "x ${ 1 /* $@ */ }"\n'),
}


@pytest.mark.parametrize("case", PLAIN)
def test_a_plain_string_keeps_the_word(tmp_path, case):
    file, text = PLAIN[case]
    renamed, count, skipped = _renamed(tmp_path, file, text.replace("@", "a").replace("&", "a"))
    assert renamed == text.replace("@", "a").replace("&", "zz")
    assert (count, skipped) == (text.count("&"), text.count("@"))


@pytest.mark.parametrize("file,text,expected", [
    ("a.sh", 'a() { echo 1; }\nx="$a $(a)"\n', 'zz() { echo 1; }\nx="$a $(zz)"\n'),
    ("b.sh", 'a=1\nx="$a $(a)"\n', 'zz=1\nx="$zz $(a)"\n'),
    ("a.php", '<?php\nfunction a() {}\necho "$a {$x->a()}";\n', '<?php\nfunction zz() {}\necho "$a {$x->zz()}";\n'),
    ("b.php", '<?php\n$a = 1;\necho "$a {$x->a()}";\n', '<?php\n$zz = 1;\necho "$zz {$x->a()}";\n'),
])
def test_a_variable_and_a_function_of_one_name_are_kept_apart(tmp_path, file, text, expected):
    assert _renamed(tmp_path, file, text)[0] == expected


def test_a_byte_order_mark_and_other_line_ends_keep_the_places(tmp_path):
    text = '\ufeffx = "é #{a}"; a = 1\r\nputs "é #{a}"\rputs "ü#{a}"\r\n'
    assert _renamed(tmp_path, "a.rb", text)[0] == text.replace("a = 1", "zz = 1").replace("{a}", "{zz}")


# The grammar does not show these uses: line of the first one.
HIDDEN = {
    "kotlin": ("a.kt", 'val a = 1\nval x = "v $a"\n', 2),
    "bash-first": ("a.sh", 'a=1\ncat <<END\n  $a\nEND\n', 3),
    "bash-before": ("a.sh", 'a=1\ncat <<END\nx\n  ${a}\n$((a+1))\nEND\n', 4),
    "bash-tab": ("a.sh", 'a=1\ncat <<-END\n\t$a\n\tEND\n', 3),
    "bash-key": ("a.sh", 'a=1\ndeclare -A m\necho "${m[a]}"\n', 3),
    "zsh": ("a.zsh", 'a=1\necho "${(U)a}"\n', 2),
    "rust": ("a.rs", 'fn f() {\n    let a = 1;\n    println!("{a}");\n}\n', 3),
    "rust-width": ("a.rs", 'fn f() {\n    let a = 1;\n    println!("{{}} {:>a$}", 2);\n}\n', 3),
    "bash-old-arithmetic": ("a.sh", 'a=1\ncat <<END\nv $[x+a]\nEND\n', 3),
    # The grammar fails on this one, so the body stands in no string node.
    "bash-not-parsed": ("a.sh", 'a=1\ncat <<END\n$[a+1]\nEND\n', 3),
}


@pytest.mark.parametrize("case", HIDDEN)
def test_a_use_that_the_grammar_does_not_show_is_refused_with_its_line(tmp_path, case):
    file, text, line = HIDDEN[case]
    with pytest.raises(RenameAnalysisError, match=rf"line {line} of .*No file was changed"):
        _renamed(tmp_path, file, text)


@pytest.mark.parametrize("file,text", [
    ("a.luau", "local a = 1\nprint(`v {a}`)\n"),
    ("A.scala", "object A { val a = 1\nval x = s\"v $a\" }\n"),
])
def test_a_use_in_a_string_is_refused_where_no_grammar_reads_the_file(tmp_path, monkeypatch, file, text):
    def no_grammar(*_arguments):
        raise ValueError("no grammar")

    monkeypatch.setattr("fastedit.inference.rename_check.parse_code", no_grammar)
    with pytest.raises(RenameAnalysisError, match="line 2 of .*No file was changed"):
        _renamed(tmp_path, file, text)


def test_a_template_of_cpp_is_no_string(tmp_path):
    reported = [{"line": 2, "column": 5, "end_column": 6}]
    assert uses_in_strings("a", [(tmp_path / "a.cpp", "std::a<int> v;\nint a = 1;\n", reported)]) == {}


def test_a_new_name_that_a_string_use_would_find_elsewhere_is_refused(tmp_path):
    text = 'def a\n  1\nend\n\ndef f\n  zz = 2\n  "#{a}"\nend\n'
    with pytest.raises(RenameAnalysisError, match="'zz' is declared"):
        _renamed(tmp_path, "a.rb", text)


def test_rename_and_its_dry_run_say_the_same_count(tmp_path):
    path = tmp_path / "a.rb"
    path.write_text('a = 1\nputs "v #{a} a", \'a\'\n')
    status, dry = _cli("rename", path, "a", "zz", "--dry-run")
    assert status == 0 and "2 replacement(s) (skipping 2 in strings/comments)" in dry, dry
    assert path.read_text() == 'a = 1\nputs "v #{a} a", \'a\'\n'
    status, answer = _cli("rename", path, "a", "zz")
    assert status == 0 and "2 replacement(s). (skipped 2 in strings/comments)" in answer, answer
    assert path.read_text() == 'zz = 1\nputs "v #{zz} a", \'a\'\n'


def _project(tmp_path, files):
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=ENOUGH_TIME)
    for name, text in files.items():
        (root / name).write_text(text)
    return root


@pytest.mark.parametrize("first,second,expected", [
    (("x.rb", "def a\n  1\nend\n"), ("y.rb", 'puts "#{a}"\n'), 'puts "#{zz}"\n'),
    (("x.sh", "a=1\n"), ("y.sh", '. ./x.sh\necho "$a"\n'), '. ./x.sh\necho "$zz"\n'),
    (("x.sh", "a() { :; }\n"), ("y.sh", 'echo "$a"\n'), 'echo "$a"\n'),
])
def test_rename_all_changes_a_file_that_uses_the_name_in_strings_alone(tmp_path, first, second, expected):
    root = _project(tmp_path, dict([first, second]))
    status, answer = _cli("rename-all", root, "a", "zz")
    assert status == 0, answer
    assert (root / second[0]).read_text() == expected
    assert f"in {1 if second[1] == expected else 2} file(s)" in answer, answer


def test_rename_all_writes_no_file_when_one_use_is_not_shown(tmp_path):
    files = {"x.kt": "val a = 1\n", "y.kt": 'val x = "$a"\n'}
    root = _project(tmp_path, files)
    status, answer = _cli("rename-all", root, "a", "zz")
    assert status == 1 and "line 1 of" in answer, answer
    assert {name: (root / name).read_text() for name in files} == files
