"""Issue 198: the subs of a Perl file and the blocks of a Terraform file are symbols."""
import pytest

from fastedit import cli
from fastedit.inference.ast_utils import get_ast_map_from_source

PERL = (
    "package P;\nuse strict;\n\nsub copy;\n\n=head2 copy\n\nCopies.\n\n=cut\n\n# Note.\nsub copy {\n  my ($x) = @_;\n  old($x);\n}\n\n"
    "# Next.\nsub two { 2 }\n\n1;\n"
)
HCL = (
    '# Note.\nresource "aws_vpc" "main" {\n  cidr = "old"\n\n  tags {\n    a = 1\n  }\n}\n\nvariable "name" {\n  default = 1\n}\n\n'
    'output "name" {\n  value = 2\n}\n\nlocals {\n  a = 1\n}\n'
)


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(name, text, *arguments):
        path = tmp_path / name
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


def _symbols(text, name, language):
    return [(f"{n.parent}.{n.name}" if n.parent else n.name, n.kind, n.line_start, n.line_end) for n in get_ast_map_from_source(text, name, language)]


def test_the_subs_of_a_perl_file():
    """`sub copy;` only announces the sub. As a symbol it would make the name ambiguous."""
    assert _symbols(PERL, "a.pm", "perl") == [("copy", "function", 13, 16), ("two", "function", 19, 19)]
    inner = "sub a {\n  my $f = sub { 1 };\n  print <<'END';\n}\nsub fake {\nEND\n}\n\nmy $g = sub {\n  2;\n};\n"
    assert _symbols(inner, "a.pl", "perl") == [("a", "function", 1, 7)]


@pytest.mark.parametrize("name", ["a.pm", "a.pl"])
def test_a_perl_sub_is_replaced_followed_and_deleted(run, name):
    code, now, _said = run(name, PERL, "edit", "--replace", "copy", "--snippet", "sub copy {\n  my ($x) = @_;\n  fresh($x);\n}\n")
    assert (code, now) == (0, PERL.replace("old", "fresh"))
    code, now, _said = run(name, PERL, "edit", "--after", "copy", "--snippet", "sub three { 3 }\n")
    assert (code, now) == (0, PERL.replace("}\n\n# Next.", "}\n\nsub three { 3 }\n\n# Next."))
    code, now, _said = run(name, PERL, "delete", "two", "--force")
    assert (code, now) == (0, PERL.replace("# Next.\nsub two { 2 }\n\n", ""))


def test_a_broken_perl_line_is_refused(run):
    assert run("a.pm", PERL, "edit", "--lines", "15:15", "--snippet", "  old($x {;")[:2] == (1, PERL)


def test_the_blocks_of_a_terraform_file():
    """The word before the name tells `variable "name"` and `output "name"` apart. `tags` is a part of its block."""
    assert _symbols(HCL, "a.tf", "hcl") == [
        ("aws_vpc.main", "block", 2, 8), ("variable.name", "block", 10, 12), ("output.name", "block", 14, 16), ("locals", "block", 18, 20),
    ]


@pytest.mark.parametrize("symbol", ["main", "aws_vpc.main"])
def test_a_terraform_block_is_replaced(run, symbol):
    block = HCL[HCL.index("resource"):HCL.index("\nvariable")]
    code, now, _said = run("a.tf", HCL, "edit", "--replace", symbol, "--snippet", block.replace("old", "fresh"))
    assert (code, now) == (0, HCL.replace("old", "fresh"))


def test_a_name_of_two_terraform_blocks_needs_the_word_before_it(run):
    code, now, said = run("a.tf", HCL, "delete", "name", "--force")
    assert (code, now) == (1, HCL)
    assert "output.name, variable.name" in said
    code, now, _said = run("a.tf", HCL, "delete", "output.name", "--force")
    assert (code, now) == (0, HCL.replace('output "name" {\n  value = 2\n}\n\n', ""))


@pytest.mark.parametrize("name", ["a.tf", "a.tfvars", "a.hcl"])
def test_a_broken_terraform_line_is_refused(run, name):
    assert run(name, HCL, "edit", "--lines", "3:3", "--snippet", "  cidr = {")[:2] == (1, HCL)


def test_a_resource_and_a_data_source_of_one_name(run):
    text = 'resource "aws_ami" "x" {\n  a = 1\n}\n\ndata "aws_ami" "x" {\n  a = 2\n}\n'
    assert [(n.parent, n.name) for n in get_ast_map_from_source(text, "a.tf", "hcl")] == [("aws_ami", "x"), ("data.aws_ami", "x")]
    code, now, _said = run("a.tf", text, "delete", "data.aws_ami.x", "--force")
    assert (code, now) == (0, 'resource "aws_ami" "x" {\n  a = 1\n}\n')
    code, now, _said = run("a.tf", text, "delete", "aws_ami.x", "--force")
    assert (code, now) == (0, 'data "aws_ami" "x" {\n  a = 2\n}\n')


def test_two_blocks_without_a_name_cannot_be_told_apart(run):
    text = "locals {\n  a = 1\n}\n\nlocals {\n  b = 2\n}\n"
    code, now, said = run("a.tf", text, "delete", "locals", "--force")
    assert (code, now) == (1, text)
    assert "ambiguous" in said


def test_a_perl_sub_that_the_grammar_misreads_is_refused_by_its_name(run):
    """The syntax node of `can` goes on to the end of the documentation, over the subs below it."""
    text = (
        "sub can { method($_[0]) }\n\npackage  # hide me\n    maybe::next;\n\nsub method { (next::method($_[0]) || return)->(@_) }\n\n"
        "1;\n\n=pod\n\nText.\n\n=cut\n"
    )
    for arguments in (["delete", "can", "--force"], ["edit", "--replace", "can", "--snippet", "sub can { 1 }\n"]):
        code, now, said = run("a.pm", text, *arguments)
        assert (code, now) == (1, text)
        assert "cannot tell where the function 'can' ends" in said


@pytest.mark.parametrize(("name", "language", "text", "known"), [
    # `(\\s{$leader})` is no quantifier to the grammar: the sub would end in that line.
    ("a.pm", "perl", "sub y {\n    my $n = 1;\n    my $s = qr{ ^ (\\s{$n}) (.*) $ }x;\n    return $s;\n}\n\nsub z {\n    2;\n}\n", {"y": False, "z": True}),
    # A mistake inside of a sub that still ends where it looks: it can be replaced to repair it.
    ("a.pm", "perl", "sub y {\n    my $n = = 1;\n}\n\nsub z {\n    2;\n}\n", {"y": True, "z": True}),
])
def test_only_a_misread_symbol_with_a_doubtful_end_is_refused(name, language, text, known):
    assert {n.name: n.end_known for n in get_ast_map_from_source(text, name, language)} == known


def test_the_error_of_a_misread_sub_can_stand_below_it(run):
    """Shortened from XML::SAX. The `}` in the third text counts as code to the grammar, so the sub ends early, without an error."""
    text = (
        "sub build_xml_sax_base {\n"
        "    my %EVENT_SPEC = (\n"
        "                     );\n"
        "    for my $ev (keys %EVENT_SPEC) {\n"
        "        $code .= <<\"        EOTOPCODE\";\n"
        "        EOTOPCODE\n"
        "       for my $h (@{$EVENT_SPEC{$ev}}) {\n"
        "            $can_string .= <<\"            EOCANBLOCK\";\n"
        "            EOCANBLOCK\n"
        "            $aload_string .= <<\"            EOALOADBLOCK\";\n"
        "                die \\$@;\n"
        "            }\n"
        "            EOALOADBLOCK\n"
        "        }\n"
        "    }\n"
        "}\n"
        "\n"
        "sub z {\n"
        "    2;\n"
        "}\n"
    )
    code, now, said = run("a.pm", text, "delete", "build_xml_sax_base", "--force")
    assert (code, now) == (1, text)
    assert "cannot tell where the function 'build_xml_sax_base' ends" in said


def test_a_variable_with_the_name_of_a_type(run):
    """Issue 232: the variable holds no block, so `aws_ami.x` is still the resource alone."""
    others = 'variable "aws_ami" {\n  a = 1\n}\n\n', 'data "aws_ami" "x" {\n  a = 1\n}\n'
    text = others[0] + 'resource "aws_ami" "x" {\n  a = 1\n}\n\n' + others[1]
    assert run("a.tf", text, "delete", "aws_ami.x", "--force")[:2] == (0, "".join(others))
