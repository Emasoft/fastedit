"""What a rename must not write, and what its answer must say about the places it chose.

A new name that the language of a file does not take (issue #250), a name that is taken already (issue #251), and
the limit of a search that goes by the name alone (issue #252).
"""

from __future__ import annotations

import keyword
import re
from pathlib import Path

from ..data_gen.ast_analyzer import (
    _CLASS_NODE_TYPES,
    _ELIXIR_KIND_PREDICATES,
    _FUNCTION_NODE_TYPES,
    _get_node_name,
    detect_language,
    parse_code,
    parse_diagnostics,
)
from ..split_join import normalize_bare_cr_for_ast, split_lines_keepends
from .rename import NAME_ALONE, RenameAnalysisError, _apply_refs_to_content

_C = (
    "auto break case char const continue default do double else enum extern float for goto if inline int long register "
    "return short signed sizeof static struct switch typedef union unsigned void volatile while _Alignas _Alignof "
    "_Atomic _Bool _Complex _Generic _Imaginary _Noreturn _Static_assert _Thread_local"
)
_JAVASCRIPT = (
    "await break case catch class const continue debugger default delete do else enum export extends false finally for "
    "function if implements import in instanceof interface let new null package private protected public return static "
    "super switch this throw true try typeof var void while with yield"
)
# The grammars read many of these as a name where no keyword can stand, so the parse alone does not find them.
# Words that are keywords only in some places, such as `type`, `get` or `var` in Java, are not here.
_KEYWORDS: dict[str, str] = {
    "python": " ".join(keyword.kwlist),
    "javascript": _JAVASCRIPT,
    "typescript": _JAVASCRIPT,
    "tsx": _JAVASCRIPT,
    "c": _C + " restrict",
    "cpp": _C + (
        " alignas alignof and and_eq asm bitand bitor bool catch char8_t char16_t char32_t class compl concept consteval "
        "constexpr constinit const_cast co_await co_return co_yield decltype delete dynamic_cast explicit export false "
        "friend mutable namespace new noexcept not not_eq nullptr operator or or_eq private protected public "
        "reinterpret_cast requires static_assert static_cast template this thread_local throw true try typeid typename "
        "using virtual wchar_t xor xor_eq"
    ),
    "go": (
        "break case chan const continue default defer else fallthrough for func go goto if import interface map package "
        "range return select struct switch type var"
    ),
    "rust": (
        "abstract as async await become box break const continue crate do dyn else enum extern false final fn for gen "
        "if impl in let loop macro match mod move mut override priv pub ref return self Self static struct super trait "
        "true try type typeof unsafe unsized use virtual where while yield"
    ),
    "java": (
        "_ abstract assert boolean break byte case catch char class const continue default do double else enum extends "
        "false final finally float for goto if implements import instanceof int interface long native new null package "
        "private protected public return short static strictfp super switch synchronized this throw throws transient "
        "true try void volatile while"
    ),
    "c_sharp": (
        "abstract as base bool break byte case catch char checked class const continue decimal default delegate do "
        "double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface "
        "internal is lock long namespace new null object operator out override params private protected public readonly "
        "ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint "
        "ulong unchecked unsafe ushort using virtual void volatile while"
    ),
    "ruby": (
        "BEGIN END alias and begin break case class def do else elsif end ensure false for if in module next nil not or "
        "redo rescue retry return self super then true undef unless until when while yield __FILE__ __LINE__ "
        "__ENCODING__"
    ),
    "swift": (
        "_ Any Self as associatedtype break case catch class continue default defer deinit do else enum extension "
        "fallthrough false fileprivate for func guard if import in init inout internal is let nil operator "
        "precedencegroup private protocol public repeat rethrows return self static struct subscript super switch throw "
        "throws true try typealias var where while"
    ),
    "kotlin": (
        "_ as break class continue do else false for fun if in interface is null object package return super this throw "
        "true try typealias typeof val var when while"
    ),
    "scala": (
        "_ abstract case catch class def do else enum export extends false final finally for given if implicit import "
        "lazy match new null object override package private protected return sealed super then this throw trait true "
        "try type val var while with yield"
    ),
    "php": (
        "__halt_compiler abstract and array as break callable case catch class clone const continue declare default do "
        "echo else elseif empty enddeclare endfor endforeach endif endswitch endwhile eval exit extends false final "
        "finally fn for foreach function global goto if implements include include_once instanceof insteadof interface "
        "isset list match namespace new null or print private protected public readonly require require_once return "
        "static switch throw trait true try unset use var while xor yield"
    ),
    "lua": "and break do else elseif end false for function goto if in local nil not or repeat return then true until while",
    "bash": "case coproc do done elif else esac fi for function if in select then time until while",
    "elixir": "after and catch do else end false fn in nil not or rescue true when",
}
_RESERVED = {language: frozenset(words.split()) for language, words in _KEYWORDS.items()}
_IGNORES_CASE = frozenset({"php"})
# Node types of a name that may be a keyword: a member in JavaScript, a variable of PHP or Bash.
_MAY_BE_A_KEYWORD = frozenset({"property_identifier", "variable_name"})
# Languages where a method may have a keyword as its name: the node above such a name, and the field it stands in.
_MEMBER_NAMES = {
    "ruby": {"method": "name", "singleton_method": "name", "call": "method"},
    "php": dict.fromkeys(
        ("method_declaration", "member_call_expression", "nullsafe_member_call_expression", "scoped_call_expression",
         "member_access_expression", "nullsafe_member_access_expression"), "name",
    ),
}
# Commands of Bash that declare the variables whose names they get as words.
_READS_INTO = frozenset({b"read", b"mapfile", b"readarray"})
# File types that tldr searches and fastedit has no language for, though the grammar of another one reads them.
_PARSED_AS = {".pyi": "python", ".pyw": "python", ".rake": "ruby", ".ksh": "bash", ".zsh": "bash", ".c++": "cpp", ".h++": "cpp"}
# What a name must look like in a file that no grammar can check.
_PLAIN_NAME = re.compile(r"[^\W\d]\w*")

# Blocks that hold names of their own and are in neither table of node types.
_ALSO_HOLDS_NAMES = frozenset({
    "impl_item", "mod_item", "namespace_definition", "namespace_declaration", "internal_module", "object_definition",
    "trait_item", "object", "object_type", "type_spec", "enum_declaration",
})
# In the tables of node types, but no block of names: a wrapper of one.
_WRAPPERS = frozenset({"decorated_definition", "template_declaration", "type_declaration"})  # Go groups types in one
_NAME_FIELDS = frozenset({"name", "left", "pattern", "declarator", "alias", "property", "parameter", "item", "variable"})
_DECLARES = re.compile(
    r"declaration|definition|declarator|specifier|signature|assignment|import|parameter|pattern|alias|property|class|module"
    r"|method|function|preproc_def|_item$|_spec$|for(each)?(_|$)|range_clause|type_switch|catch_clause|in_clause"
    r"|match_arm|let_condition|enum_constant|enum_variant|enumerator|enum_assignment|enum_body"
)
_USES = re.compile(r"call|invocation|expression|access|argument|attribute|qualified")
# One name among several at the place of a declared one: `b, c = ..`, `const {b} = ..`, `[$b] = ..` (issue #251).
# The name is declared when what holds the group declares it.
_GROUPS = re.compile(
    r"pattern|_list$|structured_binding|destructured|rest_assignment|^(tuple|list|array|map|map_content|keywords|pair"
    r"|identifiers|variable_name|list_literal)$"
)
# Nodes whose every named child is declared.
_ALL_DECLARED = frozenset({"declaration_command", "global_declaration", "exception_variable"})
# Expressions that declare the name they hold: `(b := f())`, `out var b`, `x instanceof T b`.
_DECLARING_EXPRESSIONS = frozenset({"named_expression", "declaration_expression", "instanceof_expression"})
# Languages that declare with an operator, which is no declaration node.
_MATCH_OPERATORS = {"elixir": (b"=", b"<-")}
_BRINGS_IN = frozenset({"use_declaration", "use_list", "import_declaration"})
# Languages where a bare name in a method finds a member of its class before a name from outside.
_FINDS_MEMBERS = frozenset({"cpp", "java", "c_sharp", "kotlin", "swift", "scala", "ruby"})
# The blocks that have names of their own. Python, Ruby, PHP and Bash have none: a name lives on after the block.
_JAVASCRIPT_LIKE = ("javascript", "typescript", "tsx")
_BLOCKS = {
    **dict.fromkeys(_JAVASCRIPT_LIKE, ("statement_block", "for_statement", "for_in_statement", "switch_body")),
    "java": ("block", "for_statement", "enhanced_for_statement"),
    "c_sharp": ("block", "for_statement", "foreach_statement"),
    "c": ("compound_statement", "for_statement"),
    "cpp": ("compound_statement", "for_statement", "for_range_loop"),
    "go": ("block", "for_statement", "if_statement"),
    "rust": ("block", "for_expression", "match_arm"),
}
_MEMBER_OF = (b".", b"->", b"::")
# Expressions with names of their own, which are in no table of functions; True where `:=` binds outside of them.
_OWN_SCOPES = {"python": {
    "list_comprehension": True, "set_comprehension": True, "dictionary_comprehension": True, "generator_expression": True,
    "lambda": False,
}}
# Statements of a function that declare their names for the whole file, and for the function around it that has them.
_SENT_TO_THE_TOP = {"python": ("global_statement",), "php": ("global_declaration",)}
_SENT_OUTSIDE = {"python": ("nonlocal_statement",)}
# A parameter with a default, whose `value` is worked out where the function is defined, not inside of it.
_DEFAULTS = {"python": ("default_parameter", "typed_default_parameter")}
# The names of a key of an object or of a field, which are in no scope.
_MEMBER_LEAVES = frozenset({"property_identifier", "field_identifier", "shorthand_property_identifier", "hash_key_symbol"})
# The nodes of an entry of an object that is written out, whose key no class declares.
_OBJECT_ENTRIES = frozenset({"pair", "object", "object_pattern", "hash", "keyed_element"})
# What gives a name to a block of JavaScript; `var` and a name that is only set belong to the function or the script.
_JS_LEXICAL = frozenset({
    "lexical_declaration", "class_declaration", "function_declaration", "generator_function_declaration", "catch_clause",
})
# Names of a member, of a key or of a label, and the inside of a text or comment. No scope is searched for them.
_NEVER_LOOKED_UP = re.compile(
    r"^(property_identifier|field_identifier|statement_identifier|label_name)$|symbol|string|str_text|content|comment|text$|regex|heredoc"
)


class _File:
    """One parsed file, and which of its names declare something and in which scope."""

    def __init__(self, path: Path, text: str, language: str) -> None:
        self.path = path
        self.text = normalize_bare_cr_for_ast(text)
        self.data = self.text.encode("utf-8")
        self.language = language
        self.tree = parse_code(self.text, language)
        self._fields: dict[int, dict[int, str | None]] = {}
        self._named: dict[tuple[int, str], object] = {}
        self._parts: dict | None = None
        self._sent: dict[tuple, set[bytes]] = {}
        self._only_set: dict[bytes, bool] = {}

    def at(self, place: int, name: str):
        """The smallest node around *name* at the byte *place*."""
        return self.tree.root_node.descendant_for_byte_range(place, place + len(name.encode("utf-8")))

    def leaves(self, name: str, root=None):
        wanted, waiting = name.encode("utf-8"), [root or self.tree.root_node]
        while waiting:
            node = waiting.pop()
            # A keyword such as `string` in a type of TypeScript has the text of a name but is none.
            if not node.child_count and node.is_named and node.text == wanted:
                yield node
            waiting.extend(reversed(node.children))

    def holds_names(self, node) -> str | None:
        """'function' or 'class' when *node* has a scope of its own."""
        if node.parent is None:
            return None
        if self.language == "elixir":
            return next((kind for kind in ("function", "class")
                         if node.type == "call" and _ELIXIR_KIND_PREDICATES[kind](node, self.data)), None)
        if node.type in _WRAPPERS:
            return None
        if node.type in _ALSO_HOLDS_NAMES or node.type in _CLASS_NODE_TYPES.get(self.language, ()):
            return "class"
        if self.language in _FUNCTION_NODE_TYPES:
            return "function" if node.type in _FUNCTION_NODE_TYPES[self.language] else None
        found = re.search(r"(function|class|trait)_(definition|declaration)$", node.type)
        return None if not found else "function" if found[1] == "function" else "class"

    def scope_name(self, node) -> str | None:
        """The name of a function or class, or None for one without a name, such as ``x => x``."""
        named = node.child_by_field_name("name")
        if named is None and self.holds_names(node) == "class":
            named = node.child_by_field_name("type")  # `impl Foo` in Rust
        if named is not None:
            return named.text.decode("utf-8", errors="replace")
        # Parameters right on the node and no name: _get_node_name would give its first parameter.
        if node.child_by_field_name("parameter") or node.child_by_field_name("parameters"):
            return None
        found = _get_node_name(node, self.data, self.language).rsplit("::", 1)[-1]
        return None if found == "<anonymous>" else found

    def is_name_of(self, scope, leaf) -> bool:
        name = leaf.text.decode("utf-8", errors="replace")
        # Kept per block: a list of thousands of names is asked once for each of them.
        key = scope.id, name
        if key not in self._named:
            self._named[key] = next(self.leaves(name, scope), None) if self.scope_name(scope) == name else None
        return self._named[key] == leaf

    def definition(self, leaf):
        """The function or class that *leaf* is the name of, or None."""
        node = leaf.parent
        while node is not None:
            if self.holds_names(node):
                return node if self.is_name_of(node, leaf) else None
            node = node.parent
        return None

    def field_of(self, node, above) -> str | None:
        """The field of *above* that *node* stands in."""
        fields = self._fields.get(above.id)
        if fields is None:  # all children in one pass: a list of thousands is asked once for each name in it
            fields = self._fields[above.id] = {}
            cursor = above.walk()
            more = cursor.goto_first_child()
            while more:
                fields[cursor.node.id] = cursor.field_name
                more = cursor.goto_next_sibling()
        return fields.get(node.id)

    def declares(self, leaf) -> bool:
        above = leaf.parent
        if (
            above.type.endswith("_specifier") and above.child_by_field_name("body") is None
            and above.parent is not None and self.field_of(above, above.parent) == "type"
        ):
            return False  # `struct a b;` in C is a use of the type `a`
        node = leaf
        while node.parent is not None:
            above = node.parent
            field = self.field_of(node, above)
            if above.type in _BRINGS_IN or above.type in _ALL_DECLARED:
                return True
            if field == "name" and "scoped" in above.type:  # `use a::b;`
                node = above
                continue
            if field in _NAME_FIELDS and _DECLARES.search(above.type) and (
                "assignment" in above.type or "for_" in above.type or not _USES.search(above.type)
            ):
                return True
            if field is None and (
                above.type.endswith(("parameters", "parameter_list"))
                or node == above.named_child(0)
                and re.search(
                    r"declarator|parameter$|variable_declaration|import_clause|namespace_import|const_element"
                    r"|^assignment_statement$|^case_pattern$|^enumerator$", above.type,
                )
            ):
                return True
            if field == "bound_identifier" or self._declares_by_place(node, above, field):
                return True
            # Go up through a group of names, but not from its default value, as in `const {k = b} = x`.
            if (above.start_byte, above.end_byte) != (node.start_byte, node.end_byte) and (
                field == "right" or not _GROUPS.search(above.type)
            ):
                break
            node = above
        return self.definition(leaf) is not None

    def _declares_by_place(self, node, above, field: str | None) -> bool:
        """The declarations that neither the field nor the node type above tells."""
        if field == "parameters" or field == "name" and above.type in _DECLARING_EXPRESSIONS:  # `b => ..`, `b := ..`
            return True
        if self.is_own_attribute(node, above):
            return True
        if above.type == "foreach_statement" and field is None:  # PHP: `foreach ($all as $key => $b)`
            return node != above.named_child(0) and node.type in ("variable_name", "pair", "by_ref", "list_literal")
        if above.type == "pair" and field == "key":  # a property of a JavaScript object
            return node.type == "property_identifier"
        if above.type == "binary_operator" and field == "left":
            return above.child_by_field_name("operator").text in _MATCH_OPERATORS.get(self.language, ())
        if above.type == "command" and field == "argument" and self.language == "bash":  # `read -r one two`
            name = above.child_by_field_name("name")
            return name is not None and name.text in _READS_INTO
        if above.type == "arguments" and self.language == "elixir" and above.parent.type == "stab_clause":
            return True  # the pattern before `->`, as in `case` and `fn`
        if above.type == "arguments" and self.language == "elixir":  # `def f(b)` and `def f(b) when ..`
            head = above.parent
            if head.parent.type == "binary_operator":
                head = head.parent
            return head.parent.type == "arguments" and self.holds_names(head.parent.parent) == "function"
        return False
    def declarations(self, name: str) -> list:
        return [leaf for leaf in self.leaves(name) if self.declares(leaf)]

    def may_be_a_keyword(self, node) -> bool:
        above = node.parent
        if _MAY_BE_A_KEYWORD & {node.type, above.type}:
            return True
        field = _MEMBER_NAMES.get(self.language, {}).get(above.type)
        if field is None or above.child_by_field_name(field) != node:
            return False
        # A bare call in Ruby reads the keyword; only one with a receiver reads the method.
        return field != "method" or above.child_by_field_name("receiver") is not None

    def sent(self, holder, table: dict) -> set[bytes]:
        """The names that a statement of the function or class *holder* declares for a scope outside of it."""
        kinds = table.get(self.language, ())
        if not kinds:
            return set()
        key = holder.id, kinds
        if key not in self._sent:
            names, waiting = set(), list(holder.children)
            while waiting:
                node = waiting.pop()
                if node.type in kinds:
                    names.update(part.text for part in self.leaves_of(node))
                elif not self.holds_names(node):
                    waiting.extend(node.children)
            self._sent[key] = names
        return self._sent[key]

    def set_in(self, holder) -> set[bytes]:
        """The names that the function *holder* has for itself: its parameters and what its own statements set."""
        key = holder.id, "set"
        if key not in self._sent:
            names, waiting = set(), list(holder.children)
            while waiting:
                node = waiting.pop()
                if not node.child_count and node.is_named and self.declares(node):
                    names.add(node.text)
                elif self.holds_names(node):  # a definition inside binds its own name here, and no other
                    named = self.scope_name(node)
                    names.update([named.encode("utf-8")] if named else [])
                elif node.type not in _OWN_SCOPES.get(self.language, ()):
                    waiting.extend(node.children)
            outside = self.sent(holder, _SENT_OUTSIDE) | self.sent(holder, _SENT_TO_THE_TOP)
            self._sent[key] = names - outside
        return self._sent[key]

    def is_set_there(self, leaf) -> bool:
        """Whether *leaf* is a name that an assignment sets, with no word that declares it."""
        above = leaf.parent
        while above.parent is not None and _GROUPS.search(above.type):
            above = above.parent
        return leaf.type == "identifier" and above.type == "assignment_expression"

    def is_only_set(self, leaf) -> bool:
        """Whether no statement of the file declares the name of *leaf*: JavaScript then sets it for the whole script."""
        if not self.is_set_there(leaf):
            return False
        if leaf.text not in self._only_set:
            name = leaf.text.decode("utf-8", errors="replace")
            self._only_set[leaf.text] = all(self.is_set_there(one) for one in self.declarations(name))
        return self._only_set[leaf.text]

    def leaves_of(self, node):
        waiting = [node]
        while waiting:
            node = waiting.pop()
            if not node.child_count and node.is_named:
                yield node
            waiting.extend(node.children)

    def is_own_block(self, node, leaf) -> bool:
        """Whether the name *leaf* is gone after the block *node*. The body of a function is no such block."""
        if node.type not in _BLOCKS.get(self.language, ()) or self.holds_names(node.parent):
            return False
        lexical = self.language not in _JAVASCRIPT_LIKE
        while not lexical:  # a `var` belongs to the whole function, and so does a name that is set without a declaration
            kind = leaf.child_by_field_name("kind")
            if leaf.type == "variable_declaration" or kind is not None and kind.type == "var":
                return False
            lexical = leaf.type in _JS_LEXICAL or kind is not None
            if leaf == node:
                break
            leaf = leaf.parent
        return lexical

    def class_around(self, leaf):
        """The class whose member the name *leaf* is, or None."""
        node = leaf.parent
        while node is not None:
            kind = self.holds_names(node)
            if kind and not self.is_name_of(node, leaf):
                return node if kind == "class" else None
            node = node.parent
        return None

    def is_own_attribute(self, node, above) -> bool:
        """Whether *node* is set on the object itself, as `self.name = 1` does (issue #251)."""
        if above.type not in ("attribute", "member_expression") or above.named_child(0) == node:
            return False
        if above.named_child(0).text not in (b"self", b"this", b"cls"):
            return False
        holder = above.parent
        while _GROUPS.search(holder.type):  # `self.a, self.b = ..`
            above, holder = holder, holder.parent
        return "assignment" in holder.type and holder.child_by_field_name("left") == above

    def scope(self, leaf) -> tuple:
        """Where the name *leaf* is declared. Two declarations with equal answers stand side by side."""
        # PHP and Bash keep variables apart from functions. The one that `read b` fills is a word of a command.
        variable = self.is_variable(leaf) or (leaf.type, leaf.parent.type) == ("word", "command")
        if self.is_own_attribute(leaf, leaf.parent):  # set in a method, but a member of the class
            node = leaf.parent
            while node is not None and self.holds_names(node) != "class":
                node = node.parent
            if node is not None:
                return variable, "class", self.scope_name(node) or node.start_byte
        owner = leaf.parent.child_by_field_name("scope")
        if owner is not None and leaf.parent.child_by_field_name("name") == leaf:  # `void A::f() {}` in C++ belongs to A
            return variable, "class", owner.text.decode("utf-8", errors="replace")
        if self.language in _JAVASCRIPT_LIKE and self.is_only_set(leaf):
            return variable, "top"
        # A name that `:=` binds in a comprehension of Python belongs to the scope around it.
        leaks = leaf.parent.type in _DECLARING_EXPRESSIONS
        own_scopes = [kind for kind, open_to_it in _OWN_SCOPES.get(self.language, {}).items() if not (leaks and open_to_it)]
        outside = False  # after `nonlocal a`: the next function that has the name holds it
        node, below, in_default = leaf.parent, leaf, False
        while node is not None:
            kind = self.holds_names(node)
            # The default of a parameter is worked out in the scope around its function or lambda.
            if node.type in _DEFAULTS.get(self.language, ()) and self.field_of(below, node) == "value":
                in_default = True
            if in_default and (kind == "function" or node.type in own_scopes):
                in_default = False
                below, node = node, node.parent
                continue
            if kind and self.is_name_of(node, leaf):
                receiver = node.child_by_field_name("receiver")  # a Go method belongs to the type of its receiver
                if receiver is not None:
                    owner = re.sub(r"\[.*", "", receiver.text.decode("utf-8", errors="replace").strip("()")).split()[-1]
                    return variable, "class", owner.lstrip("*")
            elif (kind or node.parent is None) and leaf.text in self.sent(node, _SENT_TO_THE_TOP):
                return variable, "top"  # `global a` in Python and PHP
            elif kind == "function" and leaf.text in self.sent(node, _SENT_OUTSIDE):
                outside = True
            elif kind == "function" and outside and leaf.text not in self.set_in(node):
                pass
            elif kind == "function" or node.type in own_scopes or self.is_own_block(node, leaf):
                return variable, "function", node.start_byte, node.end_byte
            elif kind == "class" and outside:
                pass  # `nonlocal` looks at functions only
            elif kind == "class":
                return variable, kind, self.scope_name(node) or node.start_byte  # blocks without a name are apart
            below, node = node, node.parent
        return variable, "top"

    def is_variable(self, leaf) -> bool:
        """Whether *leaf* has the sign of a variable in PHP or Bash, which keep variables apart from functions."""
        return "variable_name" in (leaf.type, leaf.parent.type)

    def body_of(self, holder):
        """The part of a class that its members stand in, without its name, its parameters and its bases."""
        named = reversed(holder.named_children)
        body = holder.child_by_field_name("body") or next((c for c in named if c.type.endswith(("body", "declaration_list"))), None)
        return body or holder

    def class_key(self, holder) -> tuple:
        """The name of the class *holder* and that of the class around it: equal for two parts of one class."""
        above = holder.parent
        while above is not None and self.holds_names(above) != "class":
            above = above.parent
        return self.scope_name(holder) or holder.start_byte, above and self.scope_name(above)

    def class_parts(self) -> dict:
        """For each class the ranges where a bare name finds its members: an extension of it counts as well."""
        if self._parts is None:
            self._parts, waiting = {}, [self.tree.root_node]
            while waiting:
                node = waiting.pop()
                waiting.extend(node.named_children)
                if self.holds_names(node) == "class":
                    body = self.body_of(node)
                    self._parts.setdefault(self.class_key(node), []).append((body.start_byte, body.end_byte))
                elif self.language == "cpp" and node.type == "function_definition":  # `void A::f() {}` stands in A
                    named = node.child_by_field_name("declarator")
                    while named is not None and named.type != "qualified_identifier":
                        # The declarator of `int& A::f()` has no field for the one inside of it.
                        inside = [c for c in named.named_children if c.type.endswith(("declarator", "qualified_identifier"))]
                        named = named.child_by_field_name("declarator") or next(iter(inside), None)
                    owner = named and named.child_by_field_name("scope")
                    if owner:
                        around = self.class_around(owner)
                        key = re.sub(r"<.*", "", owner.text.decode("utf-8", errors="replace")), around and self.scope_name(around)
                        self._parts.setdefault(key, []).append((owner.end_byte, node.end_byte))
        return self._parts

    def extents(self, leaf, scope: tuple) -> list[tuple[bool, int, int]]:
        """Where a bare use finds the name *leaf* with this *scope*. Nowhere when only a member access does."""
        if scope[1] == "top":
            return [(scope[0], 0, len(self.data) + 1)]
        if scope[1] == "function":
            return [(scope[0], scope[2], scope[3])]
        if self.is_own_attribute(leaf, leaf.parent):
            return []
        holder = self.class_around(leaf)
        if self.language == "python" and holder is not None:  # seen in the class below its place, but not inside of methods
            body, above, place = self.body_of(holder), leaf.parent, leaf.end_byte
            while above is not None and above != body:  # a statement sets it at its end; a loop comes back to its start
                if above.type in ("for_statement", "while_statement"):
                    place = above.start_byte
                elif self.holds_names(above) or above.type in ("decorated_definition", "expression_statement"):
                    place = above.end_byte
                above = above.parent
            found = []
            for child in body.named_children:
                inner = child.child_by_field_name("definition") or child
                end = self.body_of(inner).start_byte if self.holds_names(inner) else child.end_byte
                if end > place:
                    found.append((max(child.start_byte, place), end))
        elif self.language not in _FINDS_MEMBERS:
            found = []
        elif holder is None or self.scope_name(holder) not in (scope[2], None):  # `void A::f() {}` in C++
            found = self.class_parts().get((re.sub(r"<.*", "", str(scope[2])), holder and self.scope_name(holder)), [])
        elif self.language == "scala" or not self.body_of(holder).start_byte <= leaf.start_byte:
            found = [(holder.start_byte, holder.end_byte)]  # a parameter of the class, or a class beside its object
        else:
            found = self.class_parts().get(self.class_key(holder), [])
        return [(scope[0], start, end) for start, end in found]

    def is_function(self, leaf) -> bool:
        """Whether *leaf* is the name of a function."""
        defined = self.definition(leaf)
        return defined is not None and self.holds_names(defined) == "function"

    def may_not_be_named_as(self, leaf, scope: tuple, name: str) -> bool:
        """Whether *name* is the class around *leaf*, in a language that refuses such a member."""
        if scope[1] != "class" or self.language not in ("cpp", "c_sharp", "java") or leaf.parent.type.startswith("enum") and (
            leaf.parent.child_by_field_name("body") is None  # a value of an enum may have its name
        ):
            return False
        if self.language == "java":  # only a class, but it may have the name of no class around it
            if not re.search(r"(class|record|interface|enum|type)_declaration$", leaf.parent.type):
                return False
            above = leaf.parent.parent
            while above is not None:
                if self.holds_names(above) == "class" and self.scope_name(above) == name:
                    return True
                above = above.parent
            return False
        if re.sub(r"<.*", "", str(scope[2])) != name:
            return False
        holder = self.class_around(leaf)
        if holder is None:  # `void A::f() {}` in C++, where A can be a namespace too
            holder = next((d for d in map(self.definition, self.leaves(name)) if d is not None), None)
        return holder is None or "namespace" not in holder.type

    def is_bare_use(self, leaf) -> bool:
        """Whether *leaf*, which declares nothing, is looked up in the scopes around it."""
        place, above = leaf.start_byte, leaf.parent
        holder = above.parent
        if _NEVER_LOOKED_UP.search(leaf.type) or holder is not None and "scoped_property" in holder.type:  # `A::$b` in PHP
            return False
        if above.type == "macro_invocation":  # `a!()` in Rust, which keeps macros apart
            return False
        if self.language == "bash" and leaf.type == "word":  # text, unless it is the command itself
            return above.type == "command_name"
        if above.type == "literal_element" and holder.type == "keyed_element" and holder.named_child(0) == above:
            kind = holder.parent.parent.child_by_field_name("type")  # Go: a field of `T{b: 1}`, but a key of `map[..]..{b: 1}`
            return kind is not None and kind.type.endswith(("map_type", "array_type", "slice_type"))
        return not self.is_member_access(place) and not self.is_named_argument(place, leaf.text.decode("utf-8", errors="replace"))

    def is_in_a_class(self, leaf) -> bool:
        """Whether the class around *leaf* is one with objects, not a namespace or a module."""
        holder = self.class_around(leaf)
        return holder is not None and not re.search(r"namespace|module|mod_item|package", holder.type)

    def is_read_of_itself(self, place: int) -> bool:
        """Whether the member at *place* is read from the object itself, as in `self.a`, `this->a` or `Self::a`."""
        return re.search(rb"(?<![\w])(self|Self|this|cls|static|super(\(\))?)\s*(\.|->|::)\s*$", self.data[max(0, place - 40):place]) is not None

    def is_in_an_import(self, leaf) -> bool:
        node = leaf.parent
        while node is not None:
            if re.search(r"import|use_declaration|using|include|require", node.type):
                return True
            node = node.parent
        return False

    def is_parameter(self, leaf) -> bool:
        node = leaf.parent
        while node is not None and not self.holds_names(node):
            if "parameter" in node.type:
                return True
            node = node.parent
        return False

    def is_member_access(self, place: int) -> bool:
        start = max(0, place - 80)
        before = self.data[start:place].rstrip()
        if self.language == "cpp" and before.endswith(b"template"):  # `T::template a<int>`
            before = before.removesuffix(b"template").rstrip()
        if not before.endswith(_MEMBER_OF) or before.endswith(b".."):  # `...a` spreads, `0..a` is a range
            return False
        # `->` names a member in C, C++ and PHP. Elsewhere a return type or a branch follows it.
        if before.endswith(b"->") and self.language not in ("c", "cpp", "php"):
            return False
        end = start + len(before)  # a comment can end with a period too
        return "comment" not in self.tree.root_node.descendant_for_byte_range(end - 1, end).type
    def is_named_argument(self, place: int, name: str) -> bool:
        """Whether *name* at *place* names an argument of a call, as in `f(name=1)` or `f(name: 1)`."""
        node = self.at(place, name)
        while node.parent is not None and (node.parent.start_byte, node.parent.end_byte) == (node.start_byte, node.end_byte):
            node = node.parent
        above = node.parent  # None when the name is all there is in the file
        if above is None or "argument" not in above.type or above.child(0) != node:
            return False
        return above.child(1) is not None and above.child(1).type in ("=", ":")


def _reach(use: tuple[int, bool], extents: list[tuple[bool, int, int]]) -> float:
    """How far around *use* a declaration with these *extents* stands, or infinity when the use does not find it."""
    place, variable = use
    return min((end - start for kind, start, end in extents if kind == variable and start <= place < end), default=float("inf"))


def _nearest(use: tuple[int, bool], declarations: list) -> float:
    """The smallest reach of *declarations*: a use finds the one that stands nearest."""
    return min((_reach(use, extents) for extents in declarations), default=float("inf"))


def _overloads(renamed: str, path: Path, language: str, name: str, rows: tuple[int, int]) -> bool:
    """Whether the two functions *name* at *rows* of the renamed text may stand side by side."""
    from .ast_utils import get_ast_map_from_source
    from .chunked_merge import _OVERLOADS, _is_the_same_function, _line_of_the_name

    if language not in _OVERLOADS:
        return False
    lines = split_lines_keepends(renamed)
    nodes = [node for node in get_ast_map_from_source(renamed, str(path), language) if node.name == name]
    one, two = (next((node for node in nodes if _line_of_the_name(node, lines) == row), None) for row in rows)
    return one is not None and two is not None and one != two and not _is_the_same_function(one, lines, two, lines, language)


# The code inside of a string stands in a node of one of these types (issue #264). Bash has them outside of a
# string too, where tldr sees the names; PHP has none, there every named part of a string that is no text is code.
_EXPANSIONS = frozenset({
    "interpolation", "template_substitution", "string_interpolation", "interpolated_expression",
    "simple_expansion", "expansion", "command_substitution", "arithmetic_expansion",
})
_BASH_STRINGS = frozenset({"string", "heredoc_body", "herestring_redirect"})
_PHP_STRINGS = frozenset({"encapsed_string", "heredoc_body", "shell_command_expression"})
_PHP_TEXT = frozenset({"string_content", "escape_sequence"})
_PHP_CALLS = {
    "function_call_expression": "function", "member_call_expression": "name", "scoped_call_expression": "name",
    "nullsafe_member_call_expression": "name", "function_definition": "name", "method_declaration": "name",
}
# Languages that keep variables apart from functions: a use of the one is no use of the other.
_KEEPS_APART = frozenset({"bash", "php"})
# Uses that a grammar does not show: the text regions to look at, what is literal in them and what a use looks like.
# Each pattern ends with the name.
_HIDDEN = {
    # `$$` is the process id. Arithmetic ends at a `)` that closes no group of its own, and a backtick that
    # closes a call has no second one behind it. No scan runs past the next `$((`, so the time stays linear.
    "bash": (("string", "heredoc_body", "ERROR"), rb"\\.|\$\$", (
        # `${(U)a}` is how Zsh writes it, and the grammar of Bash does not read that.
        ("variable", rb"\$(?:\{(?:\([^)\n]*\))?[#!^=~+]{0,2})?NAME"), ("variable", rb"\$\[(?:(?!\$\[)[^]])*?(?<![\w$])NAME"),
        ("variable", rb"\$\(\((?:[^()]|(?<!\$)\(|\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))*?(?<![\w$])NAME"),
        ("function", rb"\$\([ \t]*NAME"), ("function", rb"`[ \t]*NAME(?=(?![\w\x80-\xff])[^`]*`)"),
    )),
    "kotlin": (("string_literal", "multiline_string_literal", "ERROR"), rb"\\.", (("variable", rb"\$\{?NAME"),)),
    # `{a}` and `{:>a$}` of a format string. Only a macro or an attribute reads its string so.
    "rust": (("string_literal", "raw_string_literal"), rb"\\u\{\w*\}|\\.|\{\{", (
        ("variable", rb"\{NAME(?=[:}])"), ("variable", rb"\{[^{}\n]*:[^{}\n]*?(?<!\w)NAME(?=\$)"),
    )),
    # No grammar in this install: the whole file is one region.
    "luau": ((), rb"\\.", (("variable", rb"`[^`\n]*?\{[^`\n]*?(?<![\w.])NAME"),)),
    "scala": ((), rb"\$\$", (("variable", rb"\$\{?NAME"),)),
}


def _is_name(node) -> bool:
    kind = node.type
    return kind.endswith(("identifier", "variable")) or kind in (
        "name", "variable_name", "word", "constant", "hash_key_symbol", "alias",
    )


def _names_in_strings(file: _File, name: str):
    """The name nodes of *name* in the code that the strings of *file* hold."""
    wanted, waiting = name.encode("utf-8"), [(file.tree.root_node, False, False)]
    while waiting:
        node, string, code = waiting.pop()
        if code and not node.child_count and node.text == wanted and _is_name(node):
            yield node
        string = string or node.type in _BASH_STRINGS
        for child in node.children:
            starts = child.type in _EXPANSIONS and (string or file.language != "bash") or (
                file.language == "php" and node.type in _PHP_STRINGS and child.is_named and child.type not in _PHP_TEXT
            )
            waiting.append((child, string, code or starts))


def _kind_of(file: _File, leaf) -> str | None:
    """'function', 'variable' or 'other' for the name *leaf* in Bash or PHP, None for a word that is only text."""
    above = leaf.parent
    if file.language == "bash":
        if above.type in ("command_name", "function_definition"):
            return "function"
        if leaf.type == "variable_name" or above.type == "subscript" or above.type == "command" and file.declares(leaf):
            return "variable"
        return None
    if above.type in ("variable_name", "dynamic_variable_name") or "member_access" in above.type:
        return "variable"
    field = _PHP_CALLS.get(above.type)
    if field and above.child_by_field_name(field) == leaf:
        return "function"
    if above.type == "subscript_expression":
        brace = above.prev_sibling
        if above.named_child(0) == leaf:
            return "variable" if above.parent.type == "dynamic_variable_name" else "other"  # `${a[0]}`
        # `"$x[a]"` is the key 'a'; only in braces is it the constant.
        if above.parent.type in _PHP_STRINGS and (brace is None or brace.type != "{"):
            return None
    return "other"


def _hidden_use(file: _File | None, data: bytes, language: str, name: str, known: set[int], kinds: set[str]) -> int | None:
    """The byte offset of the first use of *name* in a string that is not among the places *known*, or None."""
    regions, literal, patterns = _HIDDEN[language]
    wanted = name.encode("utf-8")
    nodes, waiting = [], [file.tree.root_node] if file and regions else []
    while waiting:
        node = waiting.pop()
        # A file that does not parse can leave a string outside of every string node: look at all of it.
        if (node.type in regions or node.parent is None and node.has_error) and wanted in node.text:
            nodes.append(node)
        waiting.extend(node.children)
    spans = [(node.start_byte, node.end_byte, node) for node in nodes]
    if not regions and file is None:
        spans = [(0, len(data), None)]
    found = []
    for start, end, region in spans:
        if language == "rust":
            above = region.parent
            while above is not None and above.type != "token_tree":
                above = above.parent
            if above is None:
                continue
        # A heredoc whose delimiter is quoted is plain text.
        if language == "bash" and region.type == "heredoc_body" and any(
            part.type == "heredoc_start" and re.search(rb"['\"\\]", part.text) for part in region.parent.children
        ):
            continue
        text = re.sub(literal, lambda match: b" " * len(match[0]), data[start:end])
        for kind, pattern in patterns:
            if language in _KEEPS_APART and kinds and kind not in kinds:
                continue
            pattern = pattern.replace(b"NAME", re.escape(wanted)) + (b"" if b"(?=" in pattern else rb"(?![\w\x80-\xff])")
            for match in re.finditer(pattern, text):
                place = start + match.end() - len(wanted)
                node = file.at(place, name) if region is not None else None
                # Stop at what is no code of this string: a literal, a comment, or a string that is looked at on its own.
                while node is not None and node != region and not (
                    node.type in (*regions, "raw_string", "ansi_c_string") or "comment" in node.type
                ):
                    node = node.parent
                if place not in known and (region is None or node == region):
                    found.append(place)
    return min(found, default=None)


def uses_in_strings(name: str, files: list[tuple[Path, str, list[dict]]]) -> dict[Path, list[dict]]:
    """The uses of *name* inside of strings, which `tldr references` leaves out (issue #264), as its references.

    *files* holds the path, the text and the references that tldr gave for each file. A use that the grammar of the
    file does not show raises RenameAnalysisError.
    """
    placed, wanted_kinds = [], {}
    for path, original, refs in files:
        places: list[int] = []
        _apply_refs_to_content(original, refs, name, name, places)
        suffix = path.suffix.lower()
        # A file type without a language of its own may still have a rule for its strings, as Luau does.
        language = _PARSED_AS.get(suffix) or detect_language(path) or (suffix[1:] if suffix[1:] in _HIDDEN else "")
        placed.append((path, original, language, set(places)))
        if places:
            wanted_kinds.setdefault(language, set())
    opened = []
    for path, original, language, known in placed:
        # A file of another language than the renamed one has its own names.
        if language not in wanted_kinds:
            continue
        try:
            file = _File(path, original.removeprefix("\ufeff"), language)
        except (ValueError, RuntimeError, ImportError):  # no grammar for this file
            file = None
        opened.append((path, original, language, file, known))
        if file and language in _KEEPS_APART:
            wanted_kinds[language].update(filter(None, (_kind_of(file, file.at(place, name)) for place in known)))
    found: dict[Path, list[dict]] = {}
    for path, original, language, file, known in opened:
        data = file.data if file else normalize_bare_cr_for_ast(original.removeprefix("\ufeff")).encode("utf-8")
        kinds = wanted_kinds[language]
        places = set()
        for leaf in _names_in_strings(file, name) if file else ():
            kind = _kind_of(file, leaf) if language in _KEEPS_APART else "other"
            if kind and (language not in _KEEPS_APART or not kinds or kind in kinds):
                # `"${map[a]}"` reads the variable a, or the key 'a' of an associative array.
                if language == "bash" and leaf.type == "word" and leaf.parent.type == "subscript" and leaf.start_byte not in known:
                    raise RenameAnalysisError(
                        f"'{name}' at line {leaf.start_point[0] + 1} of {path} is a subscript inside of a string: a variable, "
                        "or a key of an associative array. Change that line by hand, then rename again. No file was changed."
                    )
                places.add(leaf.start_byte)
        if language in _HIDDEN:
            hidden = _hidden_use(file, data, language, name, known | places, kinds)
            if hidden is not None:
                line = data.count(b"\n", 0, hidden) + 1
                raise RenameAnalysisError(
                    f"'{name}' may be used inside of a string at line {line} of {path}, where the grammar of {language} "
                    "does not show the name. Change that use by hand, then rename again. No file was changed."
                )
        for place in sorted(places - known):
            row = data.count(b"\n", 0, place)
            column = place - data.rfind(b"\n", 0, place)
            if row == 0 and original.startswith("\ufeff"):  # tldr counts the BOM in its columns
                column += 3
            found.setdefault(path, []).append(
                {"line": row + 1, "column": column, "end_column": column + len(name.encode("utf-8"))}
            )
    return found


class RenameCheck:
    """Looks at every file of one rename before any of them is written."""

    def __init__(self, old_name: str, new_name: str) -> None:
        self.old_name = old_name
        self.new_name = new_name
        self._notes: list[str] = []
        self._owners: dict[tuple, str] = {}  # what the renamed declarations belong to, and one place of each
        self._written_as: dict[str, str] = {}  # one place of each way a use is written that may mean something else

    def _refuse(self, reason: str) -> None:
        raise RenameAnalysisError(f"{reason} No file was changed.")

    def file(self, path: Path, original: str, renamed: str, places: list[int]) -> None:
        """Check one file. *places* are the byte offsets of the old name in *original* that become the new name."""
        original, renamed = original.removeprefix("\ufeff"), renamed.removeprefix("\ufeff")
        # Only a name in backticks, as Kotlin and Swift have it, may hold spaces. The parse judges that one.
        quoted = len(self.new_name) > 2 and self.new_name[0] == self.new_name[-1] == "`"
        if not self.new_name or not quoted and any(ch.isspace() for ch in self.new_name):
            self._refuse(f"'{self.new_name}' is no name. Choose another one.")
        language = _PARSED_AS.get(path.suffix.lower()) or detect_language(path)
        try:
            before, after = _File(path, original, language or ""), _File(path, renamed, language or "")
        except (ValueError, RuntimeError, ImportError):  # no grammar for this file
            if self.new_name in _RESERVED.get(language, ()):
                self._refuse_keyword(path, language)
            if not _PLAIN_NAME.fullmatch(self.new_name):
                self._refuse(
                    f"{path} cannot be checked, as no grammar reads it, and '{self.new_name}' is not a plain name of "
                    "letters, digits and underscores."
                )
            return
        self._check_name(before, after, places)
        self._check_taken(before, renamed, places)

    def _refuse_keyword(self, path: Path, language: str) -> None:
        self._refuse(f"'{self.new_name}' is a keyword of {language}, the language of {path}. Choose another name.")

    def _check_name(self, before: _File, after: _File, places: list[int]) -> None:
        """The new name must be one name where the old one was, and the file must parse no worse (issue #250)."""
        path, language = before.path, before.language
        word = self.new_name.lower() if language in _IGNORES_CASE else self.new_name
        if word in _RESERVED.get(language, ()) and not all(
            before.may_be_a_keyword(before.at(p, self.old_name)) for p in places
        ):
            self._refuse_keyword(path, language)
        no_name = f"'{self.new_name}' is no valid name in {path} ({language})"
        if len(parse_diagnostics(after.text, language).errors) > len(parse_diagnostics(before.text, language).errors):
            self._refuse(f"{no_name}: the file would not parse any more. Choose another name.")
        grown = len(self.new_name.encode("utf-8")) - len(self.old_name.encode("utf-8"))
        for number, place in enumerate(sorted(places)):
            shapes = []
            for file, start, name in ((before, place, self.old_name), (after, place + number * grown, self.new_name)):
                node = file.at(start, name)
                # A word with a meaning in other places stands inside of the name, as `package` in the Swift `let package = ...`.
                while not node.is_named and (node.parent.start_byte, node.parent.end_byte) == (node.start_byte, node.end_byte):
                    node = node.parent
                # The grammar of Bash reads some plain names of a `case` pattern, as `go|run_it)`, as a glob. In code
                # after an unknown macro, C++ reads a name as one kind of identifier or another by what stands there.
                kind = "word" if node.type == "extglob_pattern" and _PLAIN_NAME.fullmatch(name) else node.type
                kind = "identifier" if kind.endswith("identifier") else kind
                shapes.append((kind, start - node.start_byte, node.end_byte - start - len(name.encode("utf-8"))))
            if shapes[0] != shapes[1]:
                line = before.data.count(b"\n", 0, place) + 1
                self._refuse(f"{no_name}: at line {line} it is not read as one name, as '{self.old_name}' is. Choose another name.")

    def _check_taken(self, before: _File, renamed: str, places: list[int]) -> None:
        """Refuse a new name that means something else already (issue #251), and note what the old names were."""
        path, starts = before.path, set(places)
        old = [(leaf, before.scope(leaf)) for leaf in before.declarations(self.old_name) if leaf.start_byte in starts]
        for leaf, scope in old:
            if before.may_not_be_named_as(leaf, scope, self.new_name):
                self._refuse(
                    f"'{self.new_name}' is the class that holds '{self.old_name}' at line {leaf.start_point[0] + 1} of {path}, "
                    f"and {before.language} gives no member the name of its class. Choose another name."
                )
            place = f"{path}:{leaf.start_point[0] + 1}"
            if before.is_parameter(leaf):
                self._owners.setdefault(("parameter", path, scope), place)
            elif scope[1] == "class" and scope[2] != self.old_name:  # a constructor belongs to its class
                self._owners.setdefault(("member", scope), place)
            else:
                self._owners.setdefault(("top",), place)
        declared = {leaf.start_byte for leaf, _scope in old}
        uses = []
        for place in sorted(starts - declared):
            kind = "member" if before.is_member_access(place) else None
            if before.is_named_argument(place, self.old_name):
                kind = "parameter"
            if kind:
                row = before.data[:place].count(b"\n") + 1
                self._written_as.setdefault(kind, f"{path}:{row}")
            if kind is None:
                uses.append((place, before.is_variable(before.at(place, self.old_name))))
        new = [(leaf, before.scope(leaf)) for leaf in before.declarations(self.new_name)]
        old_extents = [before.extents(leaf, scope) for leaf, scope in old]
        new_extents = [before.extents(leaf, scope) for leaf, scope in new]
        for (other, scope), extent in zip(new, new_extents, strict=True):
            row = other.start_point[0]
            if old and before.may_not_be_named_as(other, scope, self.old_name):
                self._refuse(
                    f"'{self.new_name}' is a member of '{self.old_name}' at line {row + 1} of {path}, and {before.language} "
                    f"gives no member the name of its class: '{self.old_name}' is the class that holds it. Choose another name."
                )
            twins = [leaf for leaf, where in old if where == scope]
            # A use of the old name would find this one, if it stands nearer than the renamed one.
            seen = [use[0] for use in uses if _reach(use, extent) < _nearest(use, old_extents)]
            if not twins and not seen:
                continue
            if twins and all(before.is_function(leaf) for leaf in (other, *twins)) and all(
                _overloads(renamed, path, before.language, self.new_name, (leaf.start_point[0], row)) for leaf in twins
            ):
                self._notes.append(
                    f"'{self.new_name}' is defined at line {row + 1} of {path} too: the two are now overloads of one name."
                )
                continue
            used = before.data.count(b"\n", 0, seen[0]) + 1 if seen else 0
            where = f"in the same scope as '{self.old_name}'" if twins else f"where line {used} uses '{self.old_name}'"
            self._refuse(
                f"'{self.new_name}' is declared at line {row + 1} of {path} already, {where}. "
                "Rename that one first, or choose another name."
            )

        # A renamed member can be what a read of the new name after a `.` finds now: only types could tell.
        keys = any(leaf.type in _MEMBER_LEAVES and leaf.parent.type in _OBJECT_ENTRIES for leaf, _scope in old)
        members = keys or any(
            scope[1] == "class" and (before.is_in_a_class(leaf) or before.is_own_attribute(leaf, leaf.parent))
            for leaf, scope in old
        )
        if members:
            read = next((
                leaf for leaf in before.leaves(self.new_name)
                if before.is_member_access(leaf.start_byte) and (keys or before.is_read_of_itself(leaf.start_byte))
                and not before.declares(leaf) and not before.is_in_an_import(leaf)
            ), None)
            if read is not None:
                self._notes.append(
                    f"'{self.new_name}' is read as a member at line {read.start_point[0] + 1} of {path} already, and the "
                    f"renamed member '{self.old_name}' has that name now. Check that place."
                )
        # A use of the new name must not find the renamed one: `g = 1`, and in a function `f = 2` above `return g`.
        taken = {leaf.start_byte for leaf, _scope in new}
        for leaf in before.leaves(self.new_name):
            if leaf.start_byte in taken or not before.is_bare_use(leaf):
                continue
            use = leaf.start_byte, before.is_variable(leaf)
            now = _nearest(use, new_extents)
            hiding = next((one for (one, _scope), extent in zip(old, old_extents, strict=True) if _reach(use, extent) < now), None)
            if hiding is not None:
                self._refuse(
                    f"'{self.new_name}' is used at line {leaf.start_point[0] + 1} of {path}, and would mean the renamed "
                    f"'{self.old_name}' of line {hiding.start_point[0] + 1} there. Choose another name."
                )

    def notes(self) -> list[str]:
        """What the answer of the rename must say, each as one line."""
        notes = list(self._notes)
        kinds = {owner[0] for owner in self._owners}
        # A use after a '.' or as the name of an argument is something else when no renamed declaration is of its kind.
        others = [place for kind, place in self._written_as.items() if kind not in kinds]
        if len(self._owners) > 1 and kinds != {"top"}:
            places = ", ".join(self._owners.values())
            notes.append(
                f"'{self.old_name}' stands for more than one thing ({places}). {NAME_ALONE} Check these places."
            )
        elif others:
            notes.append(
                f"'{self.old_name}' is also written as a member or as the name of an argument ({', '.join(others)}). "
                f"{NAME_ALONE} Check these places."
            )
        return notes
