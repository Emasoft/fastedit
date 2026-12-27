# Changelog

All notable changes to FastEdit are documented in this file. Format: [Keep a Changelog](https://keepachangelog.com/).

## Unreleased

### Fixed
- **A method moved to another file (#214):** without `--after`, `move-to-file` wrote a method with its indentation below the end of the target file, with exit code 0. Python did not load that file, and in other languages the method stood outside of any class. The move is refused now, as inside one file. That holds for a function of an Elixir module and a nested Python class too. Name a method of the class that it should go to. Whether something still calls the method in its old class is not checked.
- **No half edits (#209):** a snippet without a target that brings an import and changes a function far below was written in part when the merge of the function was refused: the import was there, the function unchanged, and only a warning said so. Nothing is written now, as in text files and in `batch-edit`.
- **Methods of a generic Rust `impl` (#192):** `C.a` finds the method `a` in `impl<T> C<T>`, and in `impl m::C`. It was "not found". `C` alone still means the struct, because the `impl` has no name of its own there. Methods of a trait with a path or parameters, as in `impl<T> From<T> for C<T>`, belong to `C` too, as in `impl From<u8> for C`. In `impl Tr for C` they still belong to `Tr`.
- **Names that a move leaves behind (#161):** `move-to-file` rewrote the imports of other files, but said nothing when the source still used the moved name, or when the moved code used a function, a constant or an import that stayed behind. The program then ended with a `NameError`, with exit code 0 from the move. For Python a warning now names what each of the two files lacks, also in a dry run and in the MCP answer. Nothing is imported for you, also where that would be safe. Other languages are not checked. When the Python that runs fastedit cannot parse one of the two files, nothing is checked and a warning says so.
- **An include guard with a value (#174):** `move-to-file` put a function below the `#endif` of `#ifndef T_H`, `#define T_H 1`, so a program that includes the header twice did not compile. Such a block with the value 1 now counts as a guard when its macro is the name of the file, also with a word before it or `INCLUDED` or `GUARD` behind it (`T_H`, `PROJECT_T_H` or `T_H_INCLUDED` in `t.h`). `HAVE_T_H` and `T_H_LEVEL` do not count. A source that keeps only such a guard counts as empty, so the include of it is replaced. Any other block around the whole file with a value can be a default such as `DEBUG`: the function stands below it as before, and a warning says so.
- **A string that ends on a line of its own (#205):** when a new function is moved to the indentation of the old one, the line with the closing quotes of a multi-line string moved too, and so did a line of the string that begins with a backslash. The added spaces belong to the string, so its value changed, with exit code 0. Such lines stay where they are now.
- **New lines for a function whose first line spans several lines (#202):** in the MCP tools, `batch-edit` and `multi-edit`, a snippet of new lines alone, without a keep-marker or a line of the old body, was put above the old body as it was indented, with a success message. A brace on the next line, an annotation or a long parameter list was enough, and an unindented method under a new name landed inside the old one. Such a snippet now goes to the merge model, as with a first line of one line, so it needs the model also where it was meant to be put above the old body. With a keep-marker below the new lines no model is needed.
- **A Swift function with a closure as a parameter (#204)** is replaced in the MCP tools, `batch-edit` and `multi-edit`. It was refused, because the type of the closure was taken for a second function.
- **A function in a constant under a new name (#206):** `const b = (x) => { ... }` in the place of `const a`, and a test block under a new title, no longer need the merge model in the MCP tools, `batch-edit` and `multi-edit`, as with `edit`.
  - **Also refused now, in `edit` too:** a constant with a function under a name that the file already has. In JavaScript and TypeScript that is any constant, variable, function, class, enum or import beside it, and a function, a one-line function or a plain value (`const b = 5`) as the new text is refused as well. The file would not load. A function beside a `var` of its name is still written, because a script may have both.
- **Only the new body of an Elixir function (#207):** in the MCP tools, `batch-edit` and `multi-edit` the function lost its `do` and its `end`, with exit code 0, and the file was broken. The merge model is asked now, as in the other languages that close a function.
- **Only the new body of a function, in the MCP tools, `batch-edit` and `multi-edit` (#201):** the new body of a Python function goes to the level of the old one, whatever indentation it was given. It had to be exact: otherwise the edit was refused, or the body stood too deep. A Kotlin function keeps its braces; they were lost, and the edit was refused or, at the top of a file, written broken. The merge model still decides where a brace or `end` closes the function, for a decorated Python function, for a Python body that defines an inner function, and for one line below a parameter list that takes several lines. New lines sent together with the line that closes the function are read without the model as before, except in Kotlin and Elixir. Its answer for a whole new body was refused, because the old lines were missing. When it has exactly the function with the new body, that function is written now, with a note about the lines that are gone. One plain statement, lines that end with a conditional `return` as a guard does, and lines without a `return` where the old body ends with one are never taken for the whole body. To add lines, put a keep-marker where the old ones stay.
  - **A decorated Python function (#219):** the merge model saw the decorator above the new lines, but not the `def` line.
  - In the other Python functions, new lines alone replace the whole old body, now at any indentation and not only at the exact one. The message says how many lines are gone and names the first one, except when a single line was replaced. To add lines, put a keep-marker where the old ones stay.
  - **Also refused now:** such a body for a function that is one expression, as in `fun a(x: Int) = old(x)`. The message asks for the whole function.
- **The coding line of a Python or Ruby file (#154):** a new character such as `é` was written as UTF-8 into an ASCII file that says `# coding: latin-1`, with exit code 0, so Python read two other characters. A file is now read and written in the encoding that its coding line names, also by `create`, `append`, `prepend`, `move-to-file` and the renames. A character that the encoding does not have is refused. A file that is valid UTF-8 with such characters stays UTF-8, also when an outdated coding line says otherwise: Python reads its old and its new characters wrong alike, as before, and no warning says so. `create --content-file` keeps the bytes of the file it reads.
  - **Also refused now:** an edit that changes or removes the coding line of a file with other characters, because the bytes of the other lines would then mean something else; and an edit of a file whose bytes its encoding does not give back, which some files in cp932 have.
  - `move-to-file` converts between two files that both name their encoding. When neither does, a warning says that the same encoding was assumed.
  - In MCP `multi-edit`, a file that cannot be written in its encoding is refused alone. The call ended there, without a report of the files written before.
- **One snippet for functions far apart, without a target (#133):** the merge model was called for each function and every answer was refused. When the snippet had an import too, only the import was written, with a warning. Such an edit is now refused before the model is called; the message names the places and points to `batch-edit`. Functions far apart that share one name still go to the model, because the snippet can mean only one of them.
- **The shared model: rare waits and a lost slot (#117):**
  - With a long hub path, the socket was in the `TMPDIR` of each program, so a program with another `TMPDIR`, or one that names the hub through a link, never reached the shared process. It waited, then loaded a second model. The socket of such a hub is now in `/tmp/fastedit-<user id>`, which only this user can enter. With such a hub, restart running MCP servers after the update: an old server looks for the socket in the old place. While an old shared process runs, an edit that needs the model waits until that process ends, by default 5 minutes after its last merge, and fails when the wait for the model slot takes too long.
  - The model slot is free again when an error occurs while the memory of the model is freed.
  - Without the shared process, a cancelled edit leaves the queue for the model slot at once and no longer keeps a thread for up to 10 minutes.
- **The limit on big-file edits inside one MCP server (#116):** `max_heavy_jobs` counted by thread, and the server asks for the slots of several edits on one thread, so with a limit of 1 up to four big files were edited at once. Each edit now has a slot of its own. A call that is cancelled while it waits takes none, and the slot of a cancelled edit is free once its merge has ended.
- **A name that the file already has (#197):** `edit --replace a` with one function `b` is a rename of `a`. When the file had a `b` already, both were there afterwards, with exit code 0; when `b` stood inside `a`, the rest of `a` was gone. Both are refused now, and the message names the other place. In Rust, PHP, Kotlin and Swift such an inner function kept its old lines beside the new ones; that is refused too. Two functions that may share a name still do: overloads, Go methods of different receivers, a property and its setter, a static method in JavaScript, TypeScript and Swift, and functions under `#[cfg]`. Another visibility, `export`, `async` before the name or any other decorator does not make a second function. In Swift the labels, the types, the result, `async` and `where` do; the inner name of a parameter, its default and `throws` do not.
  - A body that only looks like the definition no longer replaces the function: `  const a = compute();` or `    class a:` in the function `a`, and `fresh();` or `if (x) { ... }` for a JavaScript or TypeScript method.
- **A complete function under a new name no longer needs the merge model in the MCP tools, `batch-edit` and `multi-edit` (#196),** as with `edit`.
- **A repeated comment above an attribute (#199):** when `#[inline]` in Rust, `//go:noinline` in Go or a decorator of a TypeScript method stands between a comment and the function, a snippet that repeats the comment wrote it a second time.
- **A PHP function, method or class written without `<?php` is read as code (#108):** the PHP parser takes it for plain text, so replacing a whole function went to the merge model and was refused. The class and function checks now hold for PHP too: a class that leaves out a method, or a snippet that repeats a second function of the file, is refused. `edit` names a fault in the snippet.
- **A comment or decorator above a complete new function (#193):** the function kept old lines of its body beside the new ones, with exit code 0 and a note. What stands above the signature now belongs to the function, which is replaced whole. With a keep-marker in a Python function it went into the body and then to the merge model; it now goes above the signature.
  - **Changed:** in Java, Kotlin, C, C++, Swift, Rust, C#, Go and PHP a doc comment at the top of the snippet takes the place of the one right above the function, as in JavaScript, TypeScript and Elixir. Both were there afterwards. The success message names the comment that is gone. An ordinary comment stays, because it can be a heading; in Go, where all comments look alike, both must start with the name they document, or with an article before it. A comment for a tool, such as `//nolint:errcheck` or `//go:noinline`, stays.
- **A method with a return type no longer needs the merge model (#194):** in the MCP tools, `batch-edit` and `multi-edit`, a complete new method whose first line goes on behind the parameters, such as `a(x: number): number {` or `throws E`, got the old signature above it and went to the model.
- **Replacing a class: what the lost-member check did not cover (#120):** `edit --replace` writes a class that loses a method and gains another, which reads as a rename, and now says which names are gone. A Rust `struct` is no longer replaced by an `impl` of it, nor a Swift `struct` by an `extension`, which deleted the type with exit code 0. The refusal no longer advises `delete` or `--lines --delete` when the first or last line of the member holds other code (a second overload, a closing brace); it names the line. Nested `enum` and `record` in C#, `record` in Java, `union` in C and C++ and `enum` in C++ are listed, so a class replace that drops one is refused. Comparing nested classes renamed to names in use no longer doubles with each level.
  - **Changed:** these new types are symbols, at the top level too, and so is the class in `class C { ... } first;`. `read`, `--replace`, `--after` and `delete` know them.
  - Code that stands behind a class on its last line, such as `first, second;` in C, goes with it in `delete` and in a replace that leaves it out. The success message names it.
  - **Also refused now:** a snippet that defines the other one of two namesakes, for example a Go method `Error` for the type `Error`.
  - A type inside an anonymous `struct` or `union` in C and C++ belongs to the named one around it, so a replace that drops it is refused.
- **A function with the name of a method can be addressed (#143):** with `K.last` and a function `last`, the bare name was refused and the refusal asked for `K.last` or `last`, so the function had no name. `last@top` is now the definition that is no member, for `edit --replace`/`--after`, `delete`, `move`, `move-to-file`, `batch-edit`, `multi-edit` and the MCP tools, and the refusal offers it. A literal symbol name still comes first. A Go method can be named by its type, `T.last`. `move-to-file` refuses a part of a class, such as a field, which it wrote alone into the other file. It also refuses a move after which the target file would not parse, or would not have the symbol, such as one type of a Go `type ( ... )` group. Where no name tells two definitions apart, the refusal says their lines and points to `--lines`.
  - **Also refused now:** the batch symbol rename refuses a name that its own file defines twice; it renames by name, so renaming `K.last` renamed the function `last` and its calls too.
- **`append` and `prepend` accept `--content-is-literal` (#118):** the note printed when `--content` names an existing file told the user to pass that flag, but only `create` and `edit` had their form of it, so `append` and `prepend` refused it as an unknown argument. Both now take it: the text is written as typed, with no `@path` and no file read. `--content -` still reads stdin.
- **A function declared inside the replaced function is no longer an "additional symbol" (#92):** `edit --replace outer` refused a snippet whose function held a nested function, naming the nested one as a second symbol. Definitions that sit inside another function or method of the snippet now belong to it. Members of a class snippet are still counted, so the class guard is unchanged.
- **Line edits show the text they targeted (#87):** `edit --lines` (replace and delete) and `lines-edit` now print the first and last line of each range on success; a replacement or `lines-edit` whose result does not parse prints them with the refusal. A range that is off by one could put a block inside the neighbouring function and still read as a success, because only the numbers were echoed.
- **A saved line edit no longer exits as failed when its message cannot be printed (#87):** on an output that cannot encode a character of the line or the path (for example `PYTHONIOENCODING=ascii`), `--insert-after`, `--insert-before`, `--replace-literal` and `--lines` wrote the file and then crashed. Such characters, and control characters, are now shown as escapes.
- **Blank anchors and symbol names are refused (#88):** an empty `--insert-after`, `--insert-before`, `--replace-literal`, `--after` or `--replace` was read as an omitted flag, so the edit reached the whole-file merge model. All are refused before any model load, in the CLI, `batch-edit`, `multi-edit`, the MCP batch tools and job manifests. In a batch entry, omit the key or use null instead of an empty string. (PRs #89, #90, #91)
- **The installer checks the tool it installed (#85):** `install-fork.sh` ran `pull` and `doctor` with whichever `fastedit` came first on PATH, which with an active virtualenv was another copy. It now runs the installed one.
- **`--indent` works in the line modes and is never ignored (#98):** a column-0 snippet takes the indentation of the line it replaces, so `--lines`, `--replace-literal`, `--insert-after` and `--insert-before` could not remove one, and `--indent 0` was accepted without effect. `--indent N` now sets the column there, and `lines-edit` takes an `"indent"` key. `--replace --indent 0` is honoured too. Where `--indent` cannot apply (`--after`, `--delete`, a snippet merged into the existing symbol, a negative number, a column that is not a whole number of tabs in a tab-indented file, a space-indented snippet that cannot be shifted by whole tabs there, a level that would push a line left of column 0, a `--replace` level that breaks the parse) it is refused with the reason. The "no change" refusal says when the snippet matched only because it had been re-indented.
- **A keep-marker edit no longer deletes the line its new line depends on (#101):** `--replace` with a marker treated any new line that sets a variable as the replacement of the one kept line that sets it. Adding `x = clean(x)` or `x += 1` therefore deleted `x = load(a)`, with exit code 0.
  - **Changed:** when the value of the new line names its own variable, and exactly one kept line at the same indentation sets that variable, the edit is refused, because the new line could follow the old one or replace it. The message shows how to write each. When several kept lines set it, the new line is added after them, as before.
  - **Edits that used to work and are now refused through a marker:** changing `x = x.strip()` to `x = x.strip().lower()`, a call argument such as `retries=3` to `retries=retries`, a tag attribute such as `value={old}` to `value={value}`, an element or attribute set from the object that holds it such as `cfg["a"] = cfg["b"]` or `self.child = Child(self)`, an `if` or loop header such as `if x := load(a):` to `if x := clean(x):`, and a new line whose comment or formatted string mentions its variable (`n = 5  # n is the limit`, `total = f"total: {a}"`). Telling these from the dangerous case needs a parser per language, and a wrong guess deletes a line.
  - **The same everywhere:** `edit --replace`, `fast_edit` and `fast_batch_edit` give the same refusal for an edit that names a symbol, and do not ask the merge model. An edit that names no symbol still goes to the model, and the merge validator rejects a merge that drops such a line.
  - **Unchanged:** a new line that does not name its variable replaces the old one. That includes a value that may read it out of sight, such as `user.total = user.add_tax()`.
  - **A line that breaks right after `=` counts too (#102):** `if let x =`, with `clean(x) {` on the next line, still deleted the old header, and a merge of the model that dropped `let x = load(a);` for such a line was accepted. Both are refused now. Three edits that were refused by mistake are written: `if let x = read(a)? {` and `if let x = a.b! {`, `if let x = read(a) && x.ok {`, and a value with an apostrophe in a name (`y = it's(x)`).
- **Replacing a whole function no longer keeps an old line beside the new ones (#105):** a `--replace` snippet with the signature, the full body and no keep-marker left the old first body line in place when two or more new lines replaced it, with exit code 0. So did a snippet that also changed the signature. The function now becomes the snippet, in the CLI and the MCP tools. This covers functions, methods, and constants or test blocks that hold a function.
  - **Lines the snippet leaves out:** where they used to stay silently, the edit is now refused if the snippet leaves out more lines in one place than it adds there, because it can also mean "add this line". The message shows how to keep them and how to drop them. With as many new lines or more, the left-out lines are removed: put a keep-marker in their place to keep them. Snippets that were already swapped whole, such as one that repeats the first body line, still are.
  - **New note:** when two or more original lines are missing after a whole-symbol swap, or one when the snippet adds no line, the success message of the CLI and of the MCP tools says how many and names the first. It appears on ordinary rewrites too, because it does not separate a changed line from a removed one. `preserve_siblings`, JSON key edits and an MCP write forced over parse errors do not show it.
  - **Kept lines are named (#107):** a function without a closing line, as in Python, is recognised only when the snippet repeats its last line. If the last line changes too, the snippet can also be a short form of "add these lines", so the old lines stay. The success message now says how many were kept, names the first, and shows how to replace the function whole. The same holds for a snippet that leaves out the closing line in other languages, and for constants or test blocks that hold a function. A whole PHP function goes to the merge model, which can refuse it (#108).
- **Replacing a class no longer deletes a method or writes a line inside one (#106):**
  - The CLI swapped a class with the snippet even when methods were left out, with exit code 0. The MCP tools did so when the snippet had no method at all. Both now refuse when more methods are missing than new, name them, and say how to keep or remove them. As many new methods as missing ones read as a rename and are written.
  - The same holds for nested types, for methods inside a nested type that stays or is renamed, and for one of several methods with the same name, such as overloads or a property setter (#115). Methods and nested types are counted separately, so a new method does not make up for a lost type. Not seen: a nested `enum` in C# and C++, a `union` in C and C++, and a `record` in Java and C#.
  - A C or C++ field such as `struct stat st;` is not a nested type, and can be left out.
  - **A complete class through the MCP tools (#111):** `fast_edit`, `fast_batch_edit`, `fast_multi_edit`, `batch-edit` and `multi-edit` refused every class snippet that holds a method. A complete class is now written as sent, also a nested one such as `Outer.C`.
    - It is refused when an old method or nested type name is missing, when the class or a nested type loses more other lines than it gains, when the class itself is renamed, and when the word before its name changes, such as `class` to `interface` or a Rust `struct` to an `impl`. Rename a member first: change its definition with `--lines`, or use `fast_rename`, which changes the name in the whole file.
    - The success message names the changed or removed lines outside the methods, decorators and the definition line included. On the command line the note about removed lines now also appears for a single changed line of a class.
    - The guard for class snippets asks the own parser when the `tldr` program gives no answer, as after a time-out. A Scala class could then reach the merge model.
    - Known limit: a field that is left out while another line is added to the same type is written, and named in that message.
    - Known limit: a class header written over fewer lines is refused, because its lines can hold fields, as in Kotlin.
  - **A qualified method works in the MCP tools and batch edits (#123):** `replace="K.go"` refused a snippet with the whole method, because it defines `go`. It is now taken like `replace="go"`, which cannot name one of two methods `go`. A snippet with a class around the method is refused for both. An Elixir module with a dot in its name, such as `Foo.Bar`, can be replaced whole.
  - **A class keeps each member once and in its place (#121):** with the members in another order, a class snippet could leave the old version of a method or field beside the new one. A new field could also land in a nested class and end it before its last methods, which is invalid Python. Both were written with exit code 0, on the command line and in the MCP tools. Such a merge is now discarded, and the class is replaced by the snippet if no method or nested type is missing and no more other lines are missing than new. Otherwise the edit is refused. In Python, Ruby and JavaScript a method with other parameters counts as the same one; elsewhere it can be an overload. PHP classes are not checked.
  - **Edits land in the right place in files with bare CR line ends (#124):** the parser and the merge did not take a bare CR for a line end and saw such a file as one line. `--after` and `after` wrote to the top of the file or did not find the symbol. `replace` in the MCP tools could write over the first line, and an edit with a keep-marker could lose a line end. One stray CR in a comment or a string was enough to put `after` into the middle of a function. An edit in such a file now gives the same text as in the LF file, and the file keeps its line ends.
  - **Files that mix line ends keep them (#129):** an edit could change the line ends of the whole function to LF, also on lines that did not change, and could remove a blank line. An unchanged line now keeps its end, a changed line gets the end of the line it replaces, and an added line that of the line above. A blank line with LF gets CR when the line above ends with CR, because the two would become one CRLF. In a class whose methods change places a line can still get another end, and so can a line that repeats often when the first and the last change of an edit are more than about 4,000 lines apart. A raw CR inside a string or a comment of the snippet becomes a line break, as it already did in files with one kind of line end.
  - **Replacing a TOML table keeps the blank line below it (#128):** the range of a table reached down to the next header, so the blank lines between them were replaced too.
  - **`move` puts a symbol in the right place, with the right blank lines (#136):** moving a method after its own class wrote it into the next function, with exit code 0. The moved symbol now has the same blank lines around it as its new neighbours, and the start and the end of the file stay as they were. A move is refused when the target is a part of the symbol, when their indentation differs, when the symbol would not stand beside the target, when another symbol would get another parent, and when the import block would go below code. A symbol can move to another block of the same depth, such as from one class or `if` block to another, and the old parent can be left empty in YAML.
  - **`fast_move` and `fast_delete` do not break a file (#146):** the MCP tools wrote a result with parse errors and only warned about it. If the file parsed before, they now refuse and leave it unchanged, as the command line does. A file that was broken before is still written, with the warning.
  - **`fast_move` and `fast_delete` keep the encoding of the file (#147):** the MCP tools wrote a Latin-1 file back as UTF-8 without a word. The command line already kept it.
  - **`move-to-file` keeps the text, the header and the line ends of every file (#149, #151, #155):** in Latin-1 files it replaced each character that is not ASCII with `U+FFFD`, a shebang or coding line above the first function moved along, and a CRLF file with an import was written with LF. All with exit code 0. Each file now keeps its encoding and its header lines, and only the import line changes. A function with text that is not ASCII is refused when the two files have different encodings. Before the first write it is checked that every new text fits its encoding and that no file has changed.
  - **`delete` and `move-to-file` see the uses of a function in files that are not UTF-8 (#152):** the search for uses left Latin-1 files out without a word. A function used only there was deleted with exit code 0, and `move-to-file` left the import as it was. The MCP tools did the same. If a file or folder cannot be read, `delete` now refuses, except for an untracked folder that git cannot open.
  - **`rename-all` and `move-to-file` find more than 10,000 uses (#158):** both took the first 10,000 uses for all of them. `rename-all` then renamed only a part and `move-to-file` left imports as they were, with exit code 0. `rename-all` also left the old name in 19 file types, among them `.pyi`, `.lua` and `.scala`. `move-to-file` also took a failed search for "no consumers found" and left the imports broken. It now refuses, also in a dry run; Ruby, Go, Lua, C and C++ go on when nothing else is left in the source file, because fastedit finds their imports without that search. A path that cannot be read is named in a warning.
  - **`move-to-file` no longer breaks files that use another function of the source file in Ruby, Lua, C and C++ (#159):** an import names a file there, and it was replaced in every file that loads the source, with exit code 0. Now it is only replaced when nothing else is left in the source. Otherwise a file that uses the moved function gets the import of the target added, and the others stay as they are. An import of the target that is there already only counts if it surely comes in time; otherwise a second one is written. A C or C++ target without an include guard cannot be included twice, so a file where this is not clear is listed for manual review. An import of another file with the same name is not touched, unless only the end of its path is known (Ruby's `require`, Lua). Go imports of a package folder are never changed. A file whose calls name the module, or that gets the function through a third file, is listed for manual review too. The answer now gives the reason.
  - **`rename`, `rename-all` and the MCP tools rename in files that are not UTF-8 (#150):** `rename` refused such a file, and the others said that the name does not occur there, or left the file out without a word. The file keeps its encoding. A new name with characters that are not ASCII is refused for such a file, because its encoding is only guessed. A batch job keeps the encoding too.
    - **Changed:** a failed search with `tldr` is now an error in these commands. It read as "no occurrences", with exit code 0.
    - `rename-all` and `fast_rename_all` name a path that cannot be read in a warning. A UTF-16 file that holds the name is not searched and counts as one: it is named by `rename-all` and `move-to-file`, and `delete` refuses unless `--force` is given.
  - **Uses in files with old Mac line ends are found (#163):** `delete`, `move-to-file` and `rename-all` missed the uses in a file whose lines end with a bare CR, with exit code 0. `rename` already found them. `move-to-file` also missed an import of the source in the first line of a Ruby, Lua, C or C++ file that starts with a byte order mark.
  - **A batch rename takes files without symbols (#162):** a job with `rename_symbol` was refused with "renamed file did not parse" when a file that uses the function has no definition of its own, such as a `.js` file with only a call. Since the fix of #158 this also hit `.pyi` and `.lua` files, which were left out without a word before. Now only a file that loses all its symbols through the rename is refused.
  - **`move-to-file` puts a function inside the include guard of a header (#165):** it went to the end of the file, below the `#endif`. A program that includes the header twice then no longer compiled, with exit code 0. In a C or C++ file whose `#ifndef` guard spans the whole file the function now stands above that `#endif`. The file can then be included twice, so a second include of it is written where an importing file was listed for manual review before. A `#define` with a value, such as `#define T_H 1`, does not count as a guard, because it can be a default that a program sets; the function goes to the end there, as before. A block with `#ifndef X` and `#define X` around the whole file counts as one, also when `X` is meant as a default.
  - **`move-to-file` does not take a default macro for an include guard (#167):** when only a block such as `#ifndef MAX`, `#define MAX 3`, `#endif` was left in the source, the header counted as empty and the include that provides `MAX` was replaced or removed, with exit code 0. A `#define` with a value is no guard now.
  - **`move-to-file` names every file it finds that needs a look (#169, #173):** a file that uses the function through its module, such as `import s` and `s.a()`, `import * as s`, `const q = require('./s')` or `s::a()`, broke with exit code 0, and the answer said that no consumers were found. Such a file is now listed for manual review, with its first use. A file that imports the target already is listed as needing no change. When there is nothing to change, the answer says that no import to change was found, because a use that the search does not see is possible. References in files of another language no longer count: moving a Ruby function listed Python files with the same name for review.
  - **`move-to-file` only changes imports that lead to the source file (#175):** it changed every import of the name, also one from another module, such as `from o import a` or `from json import dumps`. The program then called the wrong function, with exit code 0. An import that leads to another definition of the name now stays as it is.
    - **Changed:** an import is listed for manual review, and not changed, when it is not clear where it leads: a library, a package that hands the function on, a namespace that does not match the folders, nested braces in Rust, a path that a project file maps to another folder, or a single word that names a file deeper in the project.
    - Known limit: a longer path is only compared at its end, and a single word also with the files and folders at the top. So a library whose path ends like that of the source file, such as `json` beside a folder `json`, is still taken for it.
    - A move is refused when the target file imports another function with that name, unless it gives it another name.
    - PHP's `use function` and `use const` are changed too; they were overlooked without a word.
  - **A Rust group keeps `super` and `self` when `move-to-file` takes a name out of it (#175):** `use super::{a, b};` became `use ::b;`, which does not compile.
  - **A replace does not write a neighbour a second time (#137, #171):** when the snippet for `--replace a` also held the next table, key, section, rule, element, method or function of the file, that one was in the file twice afterwards, with exit code 0. The edit is now refused and names it, in `edit`, `batch-edit`, `multi-edit` and the MCP tools. A second symbol that the file does not have is written, in the library now also for TOML, YAML, Markdown and CSS. A snippet that holds the target itself twice is refused in a data format.
    - A function counts as the same one when its text up to the body is the same, so an overload is written. A neighbour with a changed signature is not recognised and is written beside the old one, as before.
    - A snippet with two documented functions was refused with a message about the documentation prefix. The second one is now written when it is new.
  - **Fewer replaces need the merge model (#139, #140):** a first line of fewer than 4 characters, such as `a:`, `# A` or `a {`, was not recognised as the first line of the target. A changed value in a YAML key with several entries, or in a Markdown section with subsections, was written by `edit --replace` but sent to the model by `fast_edit`, `batch-edit` and `multi-edit`. Both are written without a model now. A snippet that leaves out a line of the target still goes to the model there, because the swap would delete that line.
  - **A symbol is not cut off after its first line (#178):** in GraphQL, Makefile, INI and others that fastedit has no rules for, `edit --replace`, `delete` and `move` took the line with the name for the whole symbol and left the rest behind, with exit code 0. They are now refused with the advice to use `--lines`. A key whose value ends on its line, such as `x = 1` in an INI file, works as before.
    - **Changed:** replacing only the first line of such a symbol, for example a GraphQL type without a body, worked and is refused too, because the two cases look alike. `--lines N:N` does it.
    - `.mdx` files are read as Markdown. So the hook sends edits of them to fastedit, and `rename-all` searches them, as for `.md`.
    - `batch-edit`, `multi-edit` and the MCP tools still send a replace in a file without rules to the merge model, as before. It gets the snippet, not the name of the symbol.
  - **Comments and attributes go with their symbol (#142, #135):** `delete`, `move` and `move-to-file` left the comment right above a symbol behind, above the wrong symbol. In Rust `#[test]` and `#[ignore]` stayed too, so the next function became an ignored test; TypeScript decorators of a method, Elixir's `@doc` and `@spec` and the `template` line of a C++ function or class did the same. They now go with the symbol, and the answer names their lines. A blank line, another indentation, and a line that belongs to the whole file, such as a coding line, end this block.
    - In TOML, YAML and Markdown the comment above the next table, key or section counted as part of the one above. `delete` removed it, and `edit --after` put new text between the comment and its symbol. A comment below a blank line no longer belongs to the symbol above it.
    - Known limit: a comment right below the last line of a TOML table or a Markdown section, with no blank line between, belongs to that one, also when it is meant for the next. `delete` takes it.
  - **The gaps around the last symbol are right (#144, #145):** `delete` removed the blank lines below the symbol. For the last one of a class or a file that left too small a gap, or blank lines at the end of the file. It now removes those above, as `move` does. `edit --after` the last symbol put one blank line where the file uses two; it now uses the gap of that level.
    - **Changed:** this replaces the rule since 0.6.0, by which `delete` never touched the lines before a symbol, even if blank lines stayed at the end of the file.
  - **C and C++ functions have their own name (#180):** a function that returns a named type, such as `Foo make(void)`, was listed as `Foo`. So `make` was not found, and `delete Foo` deleted the function. The same happened to methods, operators and template functions. A destructor is now listed as `~K`, an operator as `operator+`.
  - **A build stage in a Dockerfile is all its instructions (#179):** only its `FROM` counted, so replacing a stage left the old instructions behind, `delete` left them without a `FROM`, and `move` put the `FROM` into another stage, with exit code 0. A stage now goes to its last instruction. A snippet of only the `FROM` still replaces only that. `Dockerfile`, `Containerfile` and names such as `Dockerfile.dev` are recognised.
    - **Changed:** `edit --after <stage>` inserts below the last instruction, not below the `FROM`.
  - **A keep-marker edit accepts a call with a text over several lines (#103):** for `x = dedent("""` … `""")` the closing bracket was not counted, so the edit went to the merge model, with the reason that the brackets do not match. The same happened to a JavaScript template text.
  - **A keep-marker in a block comment is a marker (#183):** `/* ... existing code ... */`, the JSX form `{/* ... existing code ... */}`, and the comments of SQL, Lisp, LaTeX and OCaml were not recognised. The marker was written into the file and the lines it stands for were deleted, with exit code 0.
  - **A keep-marker works beside a changed member (#127, #185):** beside a marker, `--replace` kept the old lines of a changed method, TOML, YAML or CSS key, field of a Python class or assignment, and added the new ones, with exit code 0. In JSON some of these edits were refused and others wrote the key twice. Each member of the snippet now takes the place of the old one, a new one goes beside the member that the snippet has next to it, and what the marker stands for stays. This covers classes, YAML and JSON keys, TOML tables and CSS rules.
    - **Changed:** `fast_edit`, `fast_batch_edit`, `fast_multi_edit`, `batch-edit` and `multi-edit` refused every class snippet with a method beside a marker. They now write it like the command line.
    - **Changed:** when a snippet with a marker changes or adds a member of a class, key, table or rule, the merge model is no longer asked. If there is no clear place, the edit is refused; `batch-edit`, `multi-edit` and the MCP tools could send it to the model before.
    - A changed member is replaced whole. To keep a part of it, put a marker inside it too.
    - The edit is refused, with the reason, when a member is left out between two others without a marker, when a new member stands between two markers, when a member shares its line with other code, when a changed nested class leaves out one of its methods or is there more than once, when `--indent` names another column than that of the symbol, and when the result would not parse.
    - A changed nested class with nothing in common with the old one, such as a Kotlin class with one property, is refused, as before.
    - In a Python function an assignment above the marker replaces the old one only when it would have no effect otherwise: its value has no call and nothing reads it before the old one sets the variable again. Otherwise it is added, as before.
  - **New lines above a keep-marker go below the docstring (#186):** they were put above it, or above `"use strict";`, which then lost its meaning, with exit code 0. A new docstring above a marker now replaces the old one.
  - **A YAML comment belongs to the key below it (#187):** right above a key, with no blank line before it, it counted as part of the key above. `delete` removed it, and a replaced list kept an old item, with exit code 0. A comment that stands deeper still belongs to the key above, and so does one below a list whose dashes stand in the column of the key.
  - **A missing answer of `tldr` is named (#182):** in file types without own rules, such as `.properties`, the symbols come from `tldr`. When that did not answer within 10 seconds or was not installed, `edit --replace`, `delete`, `move` and `move-to-file` said that the symbol was not found. They now say what went wrong.
    - **Changed:** a slow or busy `tldr` is waited for, without a time limit, and asked again when it says that it is busy (exit code 75). Before, fastedit gave up after 5 to 300 seconds, depending on the command. After 10 seconds a line on the error output says that it waits; Ctrl-C stops it.
    - Any other failure of `tldr`, such as too little memory or a file that is too large, is named, and the edit is refused. Only a missing `tldr` is still worked around in the check of the snippet, as before.
    - With no answer in time, another parser took over for the names in a snippet, and a complete Swift or Rust class was refused for the additional symbol `<anonymous>`.
    - `fast_read` and `fast_search` no longer hold up other requests to the MCP server while they wait. When its client goes away, the server ends the wait and exits.
    - After a changed signature, a failed check for callers is said in the note; one of its two steps was skipped without a word.
    - Without `tldr`, `delete` still goes on without the search for callers, as before.
  - **Go types are symbols (#188):** a `struct`, `interface` or other `type` declaration could not be named in `edit`, `delete` or `move`, also inside a `type ( ... )` group. In a file without functions, an edit with a keep-marker wrote a changed field twice, with exit code 0. In a group, a snippet starts with the name, without `type`.
    - **Also refused now:** a bare name that a type and a method share, as in `func (e *Error) Error() string`. It meant the method, because the type was no symbol. The refusal names both forms, `Error.Error` and `Error@top`.
  - **A method without a body is a member too (#190):** beside a keep-marker, a changed `fn f(&self);` in a Rust trait or `F()` in a Go interface was added below the old one.
  - **An edit without effect is not reported as applied (#189):** `batch-edit`, `multi-edit` and the MCP tools printed "Applied" when the snippets matched the content already. They now say that nothing changed and do not write the file, as `edit` does since #16.
  - **A wrong `FASTEDIT_MODEL_PATH` is an error (#172):** when the variable named a folder that does not exist, it was ignored without a word, and the model from the cache was loaded or downloaded. An edit that needs the model now fails with a message that names the folder, also for a wrong `--model-path`; edits that need no model still work. `fastedit pull` refuses such a folder too.
  - **Writes in a large folder are faster (#110):** each write looked at every file in the folder to find leftover temp files, so `job rollback` over many files in one folder slowed down with the square of their number. Only names of leftover temp files are looked at now. For 1,000 files the rollback takes less than half the CPU time.
  - A method that moves to another nested type, and a nested type renamed to a name that another one had, are refused too. They need an edit of their own.
  - A new line before the closing `}` or `end` of the snippet could land before the first closing line of the same text, inside a method. A closing line at the indentation of the snippet's first line now matches the end of the symbol. This also places a new line after a keep-marker correctly.

### Changed
- **One merge model for the whole machine (#112):** every CLI command that needed the model loaded its own copy, and an MCP server kept its copy for as long as it ran, outside the limit on loaded models. The first merge that needs the model now starts one background process, and all CLI commands and MCP servers of the user share it through a private local socket.
  - It runs one merge at a time and exits after 5 idle minutes. Until then it keeps the memory of one model, also after a single CLI command, which used to free it at once.
  - A merge or a model load that takes longer than 5 minutes, or that ends the process, is an error for that edit only. Waiting edits go on with a new process.
  - A program that stays open across an update of fastedit keeps sharing the model. If the update changed the messages between the two, its model edits stop with an error that asks for a restart of that program.
  - An edit that waits longer than 5 seconds says so on stderr: for the process to start, or for the model while it loads or serves another edit. If the process does not start within 60 seconds, the edit loads the model itself.
  - An MCP server no longer loads the model for an edit that does not need it. `FASTEDIT_POOL_SIZE` is ignored.
  - The default of `max_model_instances` is 1 instead of 2. It no longer counts edits that use an HTTP backend, so their number is not limited.
  - Without the shared process (Windows, `FASTEDIT_SHARED_MODEL=0`, or when it cannot start), the model is loaded in the process that needs it. An MCP server then unloads it after each edit, which is slower than before.

### Added
- **`lines-edit`: several line ranges in one all-or-nothing edit (#92):** `fastedit lines-edit FILE --edits '[{"lines": "1:1", "snippet": "..."}, {"lines": "9:9", "delete": true}]'`. Every range is numbered in the file as read and the ranges may not overlap. The merged result is parse-checked once, so a paired open and close line, which each leave the file unparsable when edited alone, can change together. Nothing is written unless the whole result passes.

## 0.8.0+fork — 2026-12-17

### Changed
- **The installer is now `scripts/install-fork.sh`**, and it always installs the merge model and the full tree-sitter grammar pack. It is the only supported way to install the fork. `scripts/install-dev.sh` installs nothing anymore and prints the new commands.
- **New `scripts/install-fork-dev.sh`:** the same install plus the development dependencies. Both scripts run remotely or from a checkout.
- **Release numbers carry a `+fork` suffix**, so they cannot be confused with upstream's, and the package is marked `Private :: Do Not Upload` so PyPI refuses it.

## 0.7.6 — 2026-12-16

### Fixed
- **A misplaced new line is refused again when a keep-marker sits between it and one of its two anchors (#63):** 0.7.5 ignored the anchor beyond the marker. It is used when the snippet has an anchor on each side of the line and the original has the two in order. A line with an anchor on one side only, across a marker, is not judged: it looks the same as a valid out-of-order section.

## 0.7.5 — 2026-12-16

### Fixed
- **`create` prints only its confirmation line (#77):** it used to echo the content of a small file, a symbol summary for a large one, or a note for an unsupported type. `duplicate` is unchanged.
- **The misplaced-line check from 0.7.4 is narrowed at keep-markers (#63):** snippet sections separated by `... existing code ...` need not be in file order, so a valid merge could be refused. This release narrowed it too far; see 0.7.6.

## 0.7.4 — 2026-12-13

### Fixed
- **A model merge that puts a new snippet line outside the lines the snippet wrote around it is refused (#63):** a line the original does not have must land between the nearest anchor lines the snippet wrote before and after it. Lines that repeat, or anchors that repeat in the original, are never judged, so the cases tested are not refused; a snippet that reorders its own anchors is not judged. Still not detected: an extra copy of a line the snippet restates, because a snippet may legitimately repeat a line; check with `fastedit diff`.

## 0.7.3 — 2026-12-12

### Changed
- **`scripts/install-dev.sh` run from a checkout now installs a built copy, not an editable one (#44):** an editable install made the user-wide `fastedit` run the live working tree, so every agent and shell on the machine picked up uncommitted edits. The editable install is now opt-in: pass `--dev`. Without it, the checkout is only the install source.

## 0.7.2 — 2026-12-12

### Fixed
- **`delete` also refuses when the caller search fails, not only when it times out (#65):** a `tldr` that exits non-zero, prints nothing, prints output that is not a JSON object, or exists but cannot start (for example its interpreter is missing) used to read as "no callers". Only exit 0 with a JSON object means no callers. With no `tldr` on `PATH` at all, `delete` still proceeds (`doctor` reports it as required). `--force` skips the check. An edit that changes a signature now names the failure in its note.

## 0.7.1 — 2026-12-12

### Fixed
- **`delete` refuses when the caller search times out (#65):** it used to treat a timeout as "no callers" and delete. Pass `--force` to delete without the check.
- **An edit that changes a signature says when the caller search timed out (#65):** it used to stay silent, which read as "no callers".
- **A multi-line snippet starting with `@` gets a useful error (#67):** it names `--snippet-is-literal` and `--snippet -` instead of failing with "File name too long".
- **The installer checks the binary it installed (#69):** it used to check only whichever `fastedit` came first on `PATH`. It also no longer prints a `pip` error when `pip` has nothing to remove.
- **The one-line install is no longer editable (#44):** the installed `fastedit` is a built copy, so a half-updated or hand-edited managed clone cannot break it. Running the script from a checkout is still editable.
- **A batch with failed chunks writes nothing (#63):** `batch-edit`, `multi-edit` and the MCP batch tools wrote the chunks that passed validation and dropped the rest, and reported success. They now refuse and name the failed edits. Still open on #63: a single misplaced line, or one extra copy of a restated line, is not detected.

### Changed
- **Batch tools no longer write a partial result:** `batch-edit`, `multi-edit` and the MCP batch tools used to write a batch whose chunks were only partly rejected, with a "Partial edit applied" warning. They now refuse and write nothing. A single `edit` still writes a partly rejected merge with the warning. The warning branches in the batch tools are now unreachable and stay as a defence.

## 0.7.0 — 2026-11-29

Minor version: inputs that older versions accepted (and sometimes mangled) are now refused or routed to the model, each with a message that names the way out.

**Upgrading from 0.6.1:** undo history that 0.6.1 recorded through a relative or symlinked path is not found by 0.7.0 (#68). Do not run the 0.6.1 `undo` blindly: with a relative path it can write another file's content. Issue #68 has the safe steps.

### Changed
- **Multi-unit replacement avoids the text-match path (#46, #47, TRDD-DNPINT3Q):** A marker-free snippet with several units at the target definition's level skips deterministic text matching. The Python CLI refuses extra top-level statements with the count and suggests `--after` for other definitions or `--after-imports` for imports. Overloads of one name count as one definition.
- **A single renamed definition is no longer refused as an "additional symbol" (#51):** a snippet for a function target that holds one differently named definition is a rename and applies. A class snippet with members gets a refusal that names `T.member`, `fastedit delete`, or a keep marker.
- **`--after` respects blank-line spacing (#45, #57):** The snippet’s own edge blank lines do not stack with the file’s separators. With no leading blank line, the leading seam mirrors the file’s gap after the anchor (at least one); at end of file the fallback is one blank line.
- **Literal commands indent by one rule (#48):** for `--insert-after`, `--insert-before`, `--replace-literal` and `--lines` with a snippet, a first line that is already indented is written verbatim. A column-0 first line takes the anchor's indentation: on the first line only when a later line already sits at or below the anchor's indentation (read as already placed), otherwise on every line (the whole snippet is shifted as a block). The notes on stderr name the anchor and both readings. A tab/space mismatch between the anchor's indentation and the snippet's later lines is refused with the file unchanged.
- **The installer warns on a checkout install (#44):** `scripts/install-dev.sh` run from a checkout prints on stderr that the user-wide `fastedit` will then run that live tree, so every agent on the machine sees its uncommitted edits.
- **`.gitignore` covers credential, key and log files:** `.env`, `.env.*`, `id_rsa*`, `*.pem`, `*.key`, `node_modules/`, `*.log` and `/.trashcan/`; the public test certificate `tests/golden/pem/original.pem` stays tracked.

### Fixed
- **The MCP server starts on a fresh install (TRDD-7VOHI3Z4):** the `mcp` extra now declares the SDK the server imports (`mcp>=1.27.0,<2`) instead of `fastmcp`. A fresh install resolved `mcp` 2, which removed `mcp.server.fastmcp`, so `fastedit-mcp` crashed on start. `fastedit doctor` now checks that module.
- **Linux ARM64 installs get a Dockerfile grammar (#62, TRDD-ZLP2KUO5):** ARM64 Linux uses `tree-sitter-containerfile`, which ships a wheel for it. Other platforms keep `tree-sitter-dockerfile`.
- **Unknown batch keys and snippet-line fan-out are refused (#63, TRDD-D8N2NBRZ):** `batch-edit` and `multi-edit` dropped keys they did not know, such as `lines`, and the resulting untargeted edits overwrote unrelated lines with exit 0. Any key other than `snippet`, `after`, `replace` and `preserve_siblings` is now refused. A model merge that writes a snippet line more times than the snippet holds it leaves the file unchanged. Not detected: a single misplaced line, or one extra copy of a line the snippet restates.
- **A body-only `--replace` snippet that restates an original line is a partial edit (#52):** it never takes the 0-token full-body swap (that swap deleted `retries = 3`, which the snippet did not restate). It goes to the model path; the warning names the escape: include the definition line to replace the whole body.
- **Markdown, TOML and YAML direct swaps check coverage per gap between restated lines (#53):** a snippet that restates the first entry and omits a later one no longer loses it silently. The gap after the last restated line is open, so it needs as many new lines as the lines it deletes; a snippet that stops early (a heading and one reworded bullet of three) goes to the model path. A faithfulness rejection no longer says "model hallucinated": it names the check that failed and what it covers, on `fast_edit`, the CLI and the MCP batch tool. The content-faithfulness check covers a line dropped, invented, re-indented or reordered, or a marker leaked. On a text file with no grammar, the text-trait check covers a count of lines, blank lines, words, characters or bytes outside what the snippet allows. Both refusals suggest restating kept lines or using the deterministic line commands. A content-faithfulness-only refusal also suggests a keep marker. By design, not a defect: the original lines between two restated lines are replaced by the new lines the snippet puts between them, however many there were. A marker-free snippet with the heading, one rewritten paragraph and the restated last paragraph replaces everything between the heading and that last paragraph; to keep a line, restate it or put a keep marker there.
- **`multi-edit` refuses two entries that name one file (#50):** a symlink, a hard link, a case variant or the same spelling twice is refused with `entries N and M name the same file`, before anything is written.
- **Undo history limits are counted and named (#49):** expired backups count with the 5-backup cap; `diff --base all` notes how many earlier edits left the history (also under "No changes detected"); a diff with no backup left says the history aged out; undo messages name both limits (the newest 5 backups of a file, for 24 hours); a file whose backups all expired starts fresh, and undoing every backup keeps the cap record.
- **`diff` and `undo` find a backup under any spelling of the path (#41, TRDD-9K2QG2XG):** backups were keyed by the path string as typed, so `fastedit diff a.md` run beside a file edited as `fastedit edit /abs/a.md` printed "No backup recorded", and two different files typed as the same relative name shared one undo history, so `undo` could restore the other file's backup. Backups are now keyed by the resolved path (`os.path.realpath`), the key the edit lock already used. After upgrading, undo history recorded before 0.7.0 under a relative, symlinked or non-normalized spelling is not found; backups expire after 24 hours.
- **Edits through a symlink change its target and keep the link (#42, TRDD-YENRK7O0):** the atomic write renamed its temp file over the path it was given, so `edit`, `append`, `--replace-literal` and the large-file stream commit turned a symlink into a regular file and never touched the target. Every writer now resolves the path first, and a link and its target share one undo history. The CLI prints `note: <link> is a symlink; writing its target <file>` on stderr. `create` on a link checks, and with `--parents` creates, the folder of the link's target, which can be outside the project.
- **The test suite no longer reinstalls your own fastedit (#43):** three installer tests ran the real installer against the real uv tool folder, so every full test run re-installed the user-wide `fastedit` as an editable install of the test checkout, and other sessions then ran that checkout's uncommitted code. They now install into a temporary HOME and uv tool folder, and fail if the machine's own install was created or changed. The tests of a rejected flag also pass `--dry-run`, so a parser regression cannot run a real install.
- **Attached documentation follows its replacement (#55):** When a JSDoc or Elixir `@doc` has one clear owner, `--replace` updates it with its definition. Ambiguous prefixes are refused with a `--lines FROM:TO` suggestion.
- **`diff` names its default backup base (#59):** The newest backup is the base. Use `--base all` to see all retained edits.
- **`diff` exits quietly when its output pipe closes (#58).**
- **Piped stdin times out without a Python shutdown crash (#60):** Reads wait up to `FASTEDIT_STDIN_TIMEOUT_S` (60 seconds by default) for EOF.

### Removed
- **Broken offline data generator (#61):** Removed the unimportable generator. The AST analyzer and merge prompt templates remain.

### Notes
- **#54 (no code change):** the stale worktree entries in that report were the main checkout's 5 dead entries, seen from fixture directories under `.scratch/` whose `.git` is empty or partial, so git resolved them to the checkout. `.scratch/` is gitignored pytest output and safe to delete.

## 0.6.1 — 2026-11-29

### Fixed
- **The installer no longer calls an installed agent skill NOT FOUND (TRDD-1CBF6AFC):** the postflight ran `npx skills list -g` under a 60 s bound, and on a machine with 894 global skills the listing timed out, so a byte-identical skill was reported missing. The postflight now checks only that the installed `SKILL.md` exists and is byte-identical to the source.

## 0.6.0 — 2026-11-29

### Added
- **Hermetic literal line primitives (#14, #17, #18, #22):** `--insert-after`/`--insert-before LITERAL` (unique full-line match), `--replace-literal` (`#N` suffix / `--occurrence N` for repeats), and `--lines FROM:TO --delete` / `--snippet` (line-range delete/replace). 0 tokens, no model, full backup/EOL/stat/lock machinery. Indent-inheritance anchors a column-0 snippet to the anchor line's indentation.
- **Global resource governor (#12 exit-137 root cause):** cross-process `flock` slots under `~/.fastedit/limits` cap loaded merge engines (`max_model_instances`) and concurrent big-file edits (`max_heavy_jobs`) machine-wide. Queued commands print a one-line status; exceeding `slot_wait_timeout_s` exits 1. Limits configurable in `~/.fastedit/limits/limits.json`; model windows are lazy — deterministic edits never build an engine.

### Changed
- **`--replace` wholesale swaps auto-re-indent to the target symbol's level (#23)**, relative body structure preserved (snippet already at that level is a byte-for-byte no-op); `--indent N` overrides.
- **`--lines` mode conflict checks run on argv alone**, before any I/O; `--snippet` requirement is enforced with a clean exit-1 naming the one snippet-free form (`--lines FROM:TO --delete`).
- **Refusals enriched (#12, #6):** keep-marker placement diagnostics, not-found messages list the remedy (nested-symbol recipe, literal `#N`, `--lines` fallback).
- **`append`/`prepend` are hermetic (#25, #29, #30, #31):** the planned bytes (separator, final newline, line ending, Markdown list indent) are spliced directly: 0 tokens, no model, no worker. Every gate stays (planner refusals, syntax check, backup and undo, lock, atomic write, >8 MiB streaming). `--model-path`, `--cache-dir`, `--timeout` and `--max-attempts` are gone from both. The open-fence refusal is whole-file and declared per format (`md_fence_unclosed`). This fixes the one-byte-short failure on a Markdown list (#29), the fenced-file failures (#30) and the dropped 2 KB payload (#31).
- **`fastedit job` append/prepend are hermetic too (TRDD-2DHO00TW):** a plan stages exactly the bytes `fastedit append`/`prepend` write, with no model. `job plan` loses `--model-path`, `--cache-dir`, `--model-timeout` and `--max-model-calls`, and a job directory no longer holds a `model-budget.json`.
- **Independent fork, installed from `main` (TRDD-1CBF6AFC):** this fork is not on PyPI; the PyPI `fastedits` is upstream's. The installer one-liner now tracks `main`, the fork's default branch (the managed clone, the raw script URL and the uvx one-liner all name it). The README, the agent skill and `--help` say so and drop every PyPI install or upgrade command except `--revert`.
- **Release check against the fork (TRDD-1CBF6AFC):** the CLI notice, the MCP banner and `fastedit doctor` read the latest version from `pyproject.toml` on `main` instead of PyPI, and name the installer one-liner as the update. A cached entry from another source (0.5.0 cached PyPI's version) is ignored.
- **The installer checks the agent skill byte for byte (TRDD-1CBF6AFC):** the postflight and `--check` compare `~/.claude/skills/fastedit/SKILL.md` with the source and report `NOT CURRENT` on a difference instead of "installed".

### Removed
- **The boundary model stack (TRDD-2DHO00TW):** `boundary_model`, `boundary_merge`, `boundary_transport` and `supervised_worker`, which only the old model path of append and prepend used.

### Fixed
- **stdin can never hang (#9, #10, #11):** every `-` payload (snippet/content/edits) reads piped stdin once, bounded by `FASTEDIT_STDIN_TIMEOUT_S` (default 60s); a TTY is refused; stdin is retired after the read; a second `-` on one invocation refuses cleanly. `@path` detection (#7) and lost permission modes restored.
- **Memory bounds (#12/#6, and prompt bounding 9ad3d77):** bounded LCS; every merge prompt is clipped before the model — 100MB single-line files can no longer explode to ~100GB of memory.
- **JSDoc/doc-comment above a replaced symbol is no longer duplicated (#3); JSON key edits splice the pair value (or rename the key) instead of refusing or wiping siblings (#4); markdown tail drops detected and diff coverage fixed (#8).**
- **Symbol addressing #5:** TS/JS `it()`/`test()`/`describe()` blocks, class constructors, and an `imports` anchor (`--after-imports`) are addressable symbols.
- **Early-stop on repeated identical model rejections across the retry loop (#19/#21); honest no-op reporting (a blank-line-only difference says where and gives the `--lines` recipe, #16/#21) — a no-op never prints an applied-edit success line anymore.**
- **Whole-line spaced keep-markers in a `--replace` snippet refuse instead of writing literal marker lines (#20).**
- **`batch-edit --edits -` reads stdin through the bounded helper; multi-edit `--file-edits -` likewise (af49eeb/6b5e12a: per-session hub isolation via `FASTEDIT_HUB_DIR`).**
- **Markdown/tail-coverage: a `--replace` snippet restating head+tail of a format symbol is accepted as the complete new text (deletions included, #24); anything else fails closed. Category-based early stop for section rewrites.**
- **MLX env robustness: `import transformers` tolerated when a spec-less `mlx` stub or a half-broken transformers install raises on import — the model still loads (verbosity suppression degrades instead of crashing).**
- **Hermetic line primitives (`--lines`, `--replace-literal`, `--insert-after`/`--insert-before`) (#26, #27, #32):** a blank anchor line no longer glues a newline onto every snippet line; a snippet keeps its trailing blank lines (only one final terminator is stripped) and a CRLF snippet no longer gains blank lines; insert-after on an unterminated last line terminates that line first; when the snippet becomes the end of the file and ends with a terminator, the file ends as the snippet ends, which is how a missing final newline is added. Model and symbol paths keep B31.
- **A keep-marker quoted in Markdown inline code no longer refuses a section `--replace` (#28):** paired backtick spans are blanked before the mid-line comment scan (`markers.INLINE_SPAN_DELIMITERS`). Every comment opener stays active in every language, so a fenced code line with a marker after code still refuses.
- **Undo past the 5-step limit names the limit (#33):** backups the per-file cap drops are counted; an exhausted history says so instead of "no undo history", and the undo that consumes the last surviving step warns. The count is advisory: a record that cannot be read or written is logged and read as 0, and never blocks an edit or an undo.
- **`--replace` no longer keeps the old line beside the changed one (#34)** when the snippet also adds a line: insertion lines no longer end the leading anchor run, and a justified replacement the splice did not perform is refused and falls through to the model path.
- **`--snippet-is-literal` and `--content-is-literal` win over the `@path` form (#35);** `--replace` warns on stderr when it drops decorator or attribute lines the snippet does not restate.
- **Line numbers match grep and tree-sitter (#36, TRDD-BSP35SC4):** only CRLF, LF and a bare CR end a line; U+2028, U+2029, U+0085, VT, FF and FS to RS are line content in `--lines`, symbol spans, delete, move, split, diff and read, and in every other site that splits file or snippet text. The `str.splitlines()` calls left read machine-written text; `tests/test_issue36_splitlines_sites.py` pins that list.
- **`create --content` text gets one final newline (#37)** when it lacks one (CRLF for CRLF text); content from `@path`, an auto-read path, `--content-file` or stdin gets none.
- **`create --content @path` keeps the line endings of the named file (#38)** (CRLF and a bare CR used to become LF), and `create` counts bare-CR lines; edit snippets keep the universal-newline read.
- **`move-to-file` drops or narrows the import of the moved symbol in the destination (#39),** which used to keep a duplicate binding; aliased imports and Swift or Elixir module imports are reported for manual review, and an emptied source file warns on stderr.
- **The parse gate counts an end-of-file body-less Python header once (#40):** it used to count it twice, so a model merge that moved such a header from the middle of a file to its end was rejected as adding a parse error.
- **No deprecation warning from the Dockerfile and Perl grammars (TRDD-BK68GALA):** their packages hand over the language as an int pointer, which tree-sitter deprecates; fastedit wraps the pointer in a `PyCapsule` before it builds the `Language`.
- **The curl one-liner no longer prints `BASH_SOURCE[0]: unbound variable` (TRDD-1CBF6AFC):** a script piped into bash has no file, so the repo-root lookup tripped `set -u` on every piped run (bash 3.2 and 5.3). A local tree now needs a script file next to a `pyproject.toml` that names `fastedits`.

## 0.5.0 — 2026-04-23

### Added
- **`fast_move_to_file` MCP tool + `fastedit move-to-file` CLI** — relocate a symbol cross-file with automatic import rewrites across all 13 supported languages (Python, TS/JS, Java, Kotlin, Rust, Go, Swift, C#, Ruby, PHP, Scala, Elixir, Lua, C/C++). Rust `use` trees handled via tree-sitter: simple, braced, arbitrary-depth nested, aliased (`as Name`), and wildcard (`*`) — the wildcard case appends an explicit import alongside the glob and surfaces an advisory note. Pass `--dry-run` for preview.
- **`--only <kind>` on `fast_rename_all` / `kind_filter` on `fast_rename_all` MCP tool** — restrict rename to `class | function | method | variable`. Resolved via tldr's structural classification, not regex.
- **`--dry-run` on `fastedit rename` / `dry_run=True` on `fast_rename` MCP tool** — parity with `rename-all`.
- **`--force` on `fastedit delete` / `force=True` on `fast_delete`** — override the new cross-file caller safety check.

### Changed
- **`fast_rename` and `fast_rename_all` AST-verified across all 13 supported languages** via `tldr references`. Strings/comments/docstrings are structurally skipped using tldr's confidence axis — real code hits at 1.0, string/comment substring noise at 0.5. On AST-native langs (Python, TS/JS, Go, Rust), refs are classified as function/method/call/import/read/variable; on the other langs the same confidence filter still gives AST-verified-quality matching. No per-language AST walk in fastedit.
- **`fast_delete` runs a cross-file caller safety check** before deleting. Refuses with a structured caller-location message (file:line:kind, up to 10 rows) if the symbol has references in other files, and suggests `fast_rename_all` as a migration path. Pass `--force` / `force=True` to bypass. Falls open with a warning note when tldr is unavailable — infra failures never fail-closed. Works across all 13 languages.
- **`fast_edit` appends an impact note** when `replace=<name>` changes the function's signature line. Reports caller counts and points at `tldr impact` / `fast_search` for detailed review. Purely informational — the edit always proceeds. Signature detection outsourced to `tldr structure` (13/13 lang coverage via tldr's per-definition `signature` field). Hot path stays subprocess-free for body-only edits (0.052ms p50 overhead verified on unchanged-signature edits).
- **Architectural refactor:** fastedit now outsources per-language AST work to tldr wherever tldr already exposes the primitive. Kind classification, signature extraction, reference discovery, and import location all go through tldr. Net code reduction in `caller_safety.py` and `rename.py` despite the feature additions.
- **MCP server instructions, per-tool descriptions, CLI help, README, and `claude-skill/SKILL.md`** all synchronized to reflect the new capabilities.

### Fixed
- **UTF-8 BOM line-1 rename bug** — `_char_col_to_byte_offset` was translating character index to byte offset while tldr already emits byte columns, causing an off-by-3 misalignment on line-1 symbols of BOM-prefixed files. Replaced with `_tldr_col_to_byte_offset` that uses tldr's column directly. Multi-byte chars before the symbol on later lines are handled correctly too.
- **`delete_symbol` no longer drops `@decorator` / `@annotation` lines** above the deleted symbol. Root cause: upstream `tldr structure` reported the wrong line-span for decorated defs. Switched to in-memory AST via `get_ast_map_from_source`.
- **`get_ast_map` debug log no longer leaks to stdout** on empty/near-empty files (surfaced during `fast_move_to_file` smoke testing). Demoted from `_log.warning` to `_log.debug`; a regression test locks stdout cleanliness.
- **Zero-match `rename-all` message** no longer says "word-boundary" (stale from the pre-AST-verified impl). Updated to "AST-verified via tldr — strings/comments/vendor dirs excluded"; regression test locks the wording for both the MCP and CLI surfaces.
- **Rust `use` tree rewriting** for `fast_move_to_file` now handles nested (arbitrary depth), aliased (`as Name`), and wildcard (`*`) cases via tree-sitter-rust. Wildcard case appends an explicit import for the moved symbol alongside the existing glob and surfaces an advisory note in the plan.

### Tests
- **756 passed** (up from 598 in 0.4.1, +158 new). Zero failures, zero xfails. 29 skipped (all intentional — per-language paths where a subsystem genuinely doesn't apply, not hidden failures).
- 91 tests from the hardening milestone (65 cross-language parametrized, 15 adversarial, 5 property/invariant, 6 tool-integration), 24 from the outsource refactor, plus regression locks on message wording, BOM line-1, decorator preservation, and Rust complex `use` cases.
- Language coverage matrix published at `docs/testing-matrix.md`: **M1, M2, M3, and M4 all verified at 13/13 languages**.

## 0.4.1 — 2026-04-23

### Fixed
- **`fast_edit(replace='ClassName', ...)` no longer spuriously rejects field-only class snippets.** The safety guard that blocks multi-symbol `replace=` snippets (to prevent silent deletion of nested methods) now uses `tldr structure`'s per-definition `kind` classification: methods and functions count as extras, field/variable/constant declarations do not. Previously the guard couldn't distinguish `private int size = 100;` from `public void set(...)`, so any `replace=ClassName` snippet containing a full class body with only a field change was rejected even though the edit was a safe direct swap. tldr is already a fastedit prerequisite (used by `fast_read`, `fast_search`, `fast_references`), so this inherits accurate per-language extraction across all 13 supported languages at ~10 ms per call. Falls back to the in-process AST analyzer if tldr is temporarily unavailable. Closes the `test_batch_edit_mixed_preserve_siblings` regression that had been carried in the backlog.
- **Signature-presence check now recognizes Java / C# / TypeScript access modifiers.** The internal helper that decides whether to auto-preserve a function/class signature (omitted signature → prepend from AST) only knew Rust's `pub` and TypeScript's `export`. `public class Cache { ... }`, `private static final class Foo { ... }`, and similar snippets were classified as "signature missing" and got their declaration prepended a second time, producing duplicated lines once the guard above stopped blocking them. The helper now accepts any sequence of modifier keywords before `class` / `struct` / `interface` / `trait` / `enum` / `impl`, and skips comment-prefixed lines (`//`, `#`, `*`, `--`) to avoid false positives from declarations referenced inside doc comments.

### Changed
- **`fastedit doctor` now reports the tldr version** (`tldr /path/to/tldr (v0.1.4)`) and treats tldr as a required dependency rather than optional, reflecting its role in the edit guard, `fast_read`, and `fast_search`. Missing-tldr now produces a failing row (exit code 1) instead of a skip.

### Tests
- **7-case regression lock for the field-vs-method guard invariant** across Python, Java, Rust, and TypeScript. Field-only class snippets pass silently; method-containing snippets raise `ValueError` with the same `additional symbol(s)` message as before. Locks both halves of the invariant so future changes to the guard can't regress one in favor of the other.

## 0.4.0 — 2026-04-23

### Added
- **`fast_rename_all` MCP tool + `fastedit rename-all` CLI** — cross-file symbol rename. Walks every supported code file under a directory, applies word-boundary rename, skips matches inside strings/comments/docstrings via tree-sitter. Prunes `.git`, `node_modules`, `__pycache__`, `target`, `dist`, `vendor`, and other common vendor/build dirs. Also prunes any directory containing a `pyvenv.cfg` (PEP 405 venv marker) so non-standard venv names like `.venv311`, `myenv`, `virtualenv` don't escape the filter. Pass `--dry-run` / `dry_run=True` to preview. Symlinks are not followed (prevents double-rename). Same-name rename is a guarded no-op. Not scope-aware (text matching with string/comment skip zones, not LSP) — unique names are safer than short common identifiers. Instant, no model. 11-case test suite covers substring collisions, dotfile dirs, binary files, and venv pruning.

### Fixed
- **Multi-line signature auto-preserve bug.** `fast_edit` with `replace='func_name'` and a body-only snippet corrupted output when the target had a multi-line parameter list (`def foo(\n    a,\n    b,\n):`). The auto-preserve path at `chunked_merge.py:496` grabbed only the first line of the signature (`def foo(`) and dropped the continuation, producing unclosed parens. Replaced the line-grab heuristic with a tree-sitter lookup of the function's `body` field — the signature is now everything from the node's start to the body's start, regardless of how many lines the parameter list spans. Verified across all 13 supported languages: Python, JavaScript, TypeScript, Rust, Go, Java, Ruby, Swift, C, C++, C#, PHP, plus Kotlin (uses unnamed `function_body` child — handled by fallback) and Elixir (parses `def foo(a) do ... end` as a call with a `do_block` child — handled by fallback). Falls back to single-line behavior for unknown grammars. 14-case parametrized regression lock plus 5 end-to-end scenario tests (single-line preserve no-regression, multi-line params, return annotations, Rust, TypeScript).

## 0.3.2 — 2026-04-23

### Fixed
- **Hook supported-extension list stays synced with the AST parser.** Thanks to [@chapayevdauren](https://github.com/chapayevdauren) (PR [#1](https://github.com/parcadei/fastedit/pull/1)) for the refactor: the hook now imports `EXTENSION_TO_LANGUAGE` directly from `fastedit.data_gen.ast_analyzer` with a hardcoded fallback for edge cases. This eliminates three silent drift bugs we'd shipped in 0.2.7 — `.mjs` and `.cjs` were in the hook's allow-list but not in the parser (edits redirected to `fast_edit`, which then errored); `.hxx` same; `.hh` was in the parser but not in the hook (silently missed the redirect). Single source of truth now.
- **Dotfiles and extensionless files fall through to built-in Edit.** `Makefile`, `Dockerfile`, `.env`, `.bashrc`, `.gitignore`, `README` — `Path.suffix` is empty for any name that starts with a dot or has no dot at all, so under the 0.3.0 logic (`if ext and ext not in SUPPORTED: fall_through`) they hit the empty-`ext` short-circuit and got blocked by the default deny path. Flagged by CodeRabbit on PR #1. Condition is now `if file_path and ext not in SUPPORTED: fall_through`, which treats any file without a recognized code extension as "not ours" — correct for every real non-code file type.

### Changed
- **Narrowed the hook's fallback `except Exception` to `except ImportError`**, also per CodeRabbit review. If `ast_analyzer` ever has a real bug (SyntaxError, NameError) we want it to surface, not be silently masked by the hardcoded fallback.

### Tests
- **First test suite in the repo.** `tests/test_hook.py` covers all 23 supported extensions (blocked with redirect), 11 common unsupported extensions (fall through silently), 6 dotfile / extensionless names (fall through), uppercase extensions, and missing `file_path`. 34 cases total, all passing. Contributed by Dauren, extended here for the dotfile regression.

## 0.3.1 — 2026-04-23

### Added
- **`fastedit doctor` now includes a remote version check.** The `fastedits package` row shows `{version} (up to date)` when current, or `{version} → {latest} available (uv tool upgrade fastedits)` when a newer release exists. Shares the 24-hour PyPI-fetch cache (`~/.cache/fastedit/update-check.json`) and `FASTEDIT_NO_UPDATE_CHECK=1` escape hatch with the existing CLI exit notice and MCP banner — one HTTP call per day across all three surfaces. Falls back gracefully to `{version} (remote version check unavailable)` when PyPI can't be reached.

### Changed
- **`update_check` module grew a public `get_version_info()` helper** returning a `(current, latest)` tuple. `get_update_notice()` now builds on it instead of duplicating the cache-and-fetch logic.

## 0.3.0 — 2026-04-23

### Added
- **`fastedit doctor`** — self-diagnostic that reports install health at a glance. Checks the three binaries on PATH (`fastedit`, `fastedit-mcp`, `fastedit-hook`), Python version, installed package version, optional backend extras (`mlx`, `vllm`, `fastmcp`), model cache (path, size, actual `.safetensors` presence, honors `FASTEDIT_MODEL_PATH`), Claude Code MCP config sanity (both `~/.claude.json` and `$(pwd)/.mcp.json`, with stale-path detection), and tldr availability. Prints per-section rows with ✓/!/✗/– markers and exits non-zero if any required check fails. Use as the first diagnostic when anything goes wrong — most common install issues (wrong extras, missing weights, stale MCP config) are now visible in one command.
- **`fastedit mcp-install`** — writes the fastedit entry into Claude Code's MCP config in one command. Defaults to `--scope user` (`~/.claude.json`); pass `--scope project` to write `$(pwd)/.mcp.json`. Idempotent: detects an existing matching entry and exits. Safe on upgrades: if a stale entry exists (e.g. hardcoded venv path from an older install), the old entry is printed, the config is backed up with a timestamped `.bak-*` suffix, and the entry is replaced with `{"command": "fastedit-mcp", "type": "stdio"}`. Warns but still writes if `fastedit-mcp` isn't on PATH yet.

## 0.2.9 — 2026-04-23

### Added
- **`fastedit-mcp` console entry point.** The MCP server is now installable as a standalone binary alongside `fastedit` and `fastedit-hook`, so MCP config files can use `"command": "fastedit-mcp"` with no hardcoded venv paths, no `python -m` invocation, no `python` vs `python3` ambiguity. Works identically in Claude Code, Cursor, Continue, and any other MCP host.

### Fixed
- **`fastedit pull` silently skipping weight download.** The cache-hit check used `any(cached_path.iterdir())`, which returned True on a partial cache (config.json + tokenizer.json present, `.safetensors` shards missing). `fastedit pull` then reported `Model ready` without downloading the weights, and every subsequent edit call failed at inference time with a cryptic model-load error. The check now requires at least one `*.safetensors` file in the cache before returning, so partial caches trigger a real download.

### Changed
- **README install + MCP setup aligned with how the package actually ships.** Primary install commands now include the `mcp` extra (`uv tool install 'fastedits[mlx,mcp]'` on Apple Silicon, `[vllm,mcp]` on GPU, `[mcp]` for external-server setups) — previously users who followed the README ended up with the MCP server importable but its `fastmcp` dependency missing, and got `ModuleNotFoundError: No module named 'mcp'` on first connect. `fastedit pull` examples now use the required `--model mlx-8bit` / `--model bf16` flag (`--model` became required in 0.2.8). The MCP config example now uses `"command": "fastedit-mcp"` (the new entry point) instead of `"command": "python", "args": ["-m", "fastedit.mcp_server"]`.

## 0.2.8 — 2026-04-23

### Fixed
- **`fastedit pull` broken default.** The CLI's `--model` default was `fastedit-1.7b-mlx-8bit`, a legacy long-form name that `model_download.py` no longer registers (valid names are `mlx-8bit` and `bf16`). Running `fastedit pull` with no args raised `RuntimeError: Unknown model 'fastedit-1.7b-mlx-8bit'`. Fixed by making `--model` required with `choices=["mlx-8bit", "bf16"]` — no silent platform default, argparse prints both options on error, and Linux/GPU users aren't tricked into downloading MLX weights they can't run.

## 0.2.7 — 2026-04-23

### Fixed
- **`fastedit-hook` blanket-denying non-code Edits.** The PreToolUse hook that
  redirects Claude Code's built-in `Edit` tool to `fast_edit` was firing on every
  file — Markdown, YAML, TOML, JSON, plain text — even though FastEdit can't
  parse those formats. Callers saw `error: Use fast_edit MCP tool instead` when
  trying to edit READMEs, changelogs, or config files. Fixed by whitelisting
  the extensions FastEdit actually handles (.py, .js/.jsx/.mjs/.cjs, .ts/.tsx,
  .rs, .go, .java, .c/.h, .cpp/.cc/.cxx/.hpp, .rb, .php, .swift, .kt/.kts,
  .cs, .ex/.exs). Non-code Edits now fall through to the built-in tool as
  they should.

### Changed
- **README install section is now PEP 668-aware.** Dropped the bare
  `pip install fastedits` instructions — they fail out of the box on Homebrew
  and distro-managed Python. New default: `uv tool install 'fastedits[mlx]'`,
  with pipx and plain-venv alternatives listed underneath. tldr is correctly
  labeled as optional (only read/search tools need it; editing runs pure
  in-memory tree-sitter).

## 0.2.6 — 2026-04-23

### Added
- **PyPI version check with MCP-aware surfacing.** On the first successful `fast_edit` /
  `fast_batch_edit` call in an MCP server session, if a newer release exists on PyPI, the
  tool response gets a one-line banner appended so the host LLM can relay the notice to the
  human who actually owns the environment. The model can't `pip install`, so the notice
  targets the user through the model's next turn. Subsequent calls in the same session are
  silent. CLI runs get a stderr notice on exit. Checks cache for 24 h in
  `~/.cache/fastedit/update-check.json`. Silent when up-to-date, on network failure, or when
  `FASTEDIT_NO_UPDATE_CHECK=1` is set. Uses stdlib `urllib` — no new dependencies.

### Changed
- **MCP tool instructions rewritten around minimal-payload patterns.** The `fast_edit` tool
  description and the top-level FastMCP instructions now lead with the six use-case patterns
  (add-guard / append / middle / full-replace / after / preserve_siblings) paired with the
  minimal snippet shape for each. The marker-position semantics (top/bottom/middle insert)
  and short marker forms (`#...` / `//...` / `…`) shipped in 0.2.4 are now surfaced to every
  LLM that picks up the tool, not buried in the changelog. Signature auto-preserve (0.2.2)
  is stated explicitly: `replace='name'` carries the def/fn/class line, so the snippet should
  omit it.
- **README teaser updated** to use the minimal form — short `#...` marker, no signature line.
  Shows what the calling agent actually writes today, not the 0.2.0 long form.

No breaking changes — all existing payloads keep working.

## 0.2.5 — 2026-04-23

### Fixed
- **Refined `wrap_block` guard.** The guard introduced in 0.2.4 was over-aggressive — it would block any marker-position snippet whose first new line ended with `:` or `{`, which caught the very common "add-guard" pattern (inserting an early-return guard at the top of a function). The guard now compares indent alignment between the block-opener and the marker: if they're at the same indent, it's an add-guard (deterministic path runs); if the marker is deeper than the block-opener, it's a genuine wrap-block (falls through to the model, as before). Unblocks the single most common `modify_inside` fixture pattern for tool-call savings.

## 0.2.4 — 2026-04-23

### Added
- **Marker-position semantics.** Snippets with a `# ... existing code ...` marker but no anchor lines can now express position implicitly:
  - `<new_lines> + marker` inserts new_lines at the top of the function body
  - `marker + <new_lines>` inserts new_lines at the bottom
  - Existing anchor-based and full-body-replace behaviors are unchanged.
  This drops the redundant "one anchor line required" for simple insertions.
- **Short marker support.** Three new marker forms are accepted, each fewer tokens than the original:
  - `#...` (Python / Ruby / Elixir) — 2 tokens
  - `//...` (JS / TS / Rust / Go / Java / C / C++ / Swift / Kotlin / C# / PHP) — 2 tokens
  - `…` (Unicode ellipsis — language-agnostic) — 1 token
  The legacy `# ... existing code ...` / `// ... existing code ...` forms continue to work. Internally, all forms are normalized to the canonical long form before processing.

These two features combined let calling agents emit snippets that are just `<new_code>` + one short marker — meaningfully closer to the "just the change" ideal for tool-call payloads.

## [0.2.3] — 2026-04-23

### Fixed
- `fast_edit` with `replace=<method_name>` now correctly handles partial edits inside a class method. The deterministic fast path previously retained old method body lines alongside the new ones when the snippet used `# ... existing code ...` markers with minimal context, silently corrupting the output. Regression test covers both Python methods and one non-Python equivalent.
- Added `[tool.hatch.build.targets.sdist]` config to pyproject.toml — prevents a 1.6 GB sdist on release builds by explicitly listing what to include/exclude. Previously this config was only applied locally in the release workspace and got lost on clean builds.

## [0.2.2] — 2026-04-23

### Fixed
- **Silent signature corruption in `replace=` fast path** — `fast_edit` with `replace=<name>` no longer silently corrupts the file when the snippet omits the function signature. FastEdit now auto-prepends the signature from the AST when it's missing from the snippet — matching the design intent of `replace=` as a structural targeting kwarg. Previously the deterministic fast path treated a body-only snippet as the full new body, wiping the `def`/`fn`/`func` line and reporting success anyway. Scoped to function/method/class-like kinds; constants and other value-like targets keep their full-replacement semantics. Regression covered by `tests/test_replace_without_signature.py` (Python + Rust, happy path, top-marker variant).

## [0.2.1] — 2026-04-22

### Fixed
- **Stale-AST corruption on chained edits** — chained `fast_edit` calls on the same file no longer corrupt output when prior edits shift line numbers. Root cause: `chunked_merge` relied on the `tldr` daemon's AST cache, which can return stale line numbers after the file is modified (file-watcher invalidation race). Fixed by parsing the source in-memory with tree-sitter directly in the edit path — no subprocess, no daemon, no cache staleness. Affected paths: `replace=` deterministic text-match, `replace=` direct-swap, `after=` insertion, and `_merge_preserve_siblings`. Regression covered by `tests/test_chained_edits_stale_ast.py` (Python + Rust fixtures plus a monkeypatched stale-AST simulation).

## [0.2.0] — 2026-04-22

### Added
- **Elixir language support** — `.ex` / `.exs` extension registration, tree-sitter-elixir dependency, call-node filtering for `def`/`defp`/`defmacro`/`defmodule`/`defprotocol`/`defimpl`. (FASTEDIT-003, commits a956476, 542248f, fa393ea)
- **Direct-swap fast path** — when `replace=X` is set and the snippet is a complete new definition of X with no markers, chunked_merge now performs a pure AST region swap with zero model tokens. Applies to `change_signature`, `extend_literal`, and full-function `wrap_block` patterns. (FASTEDIT-004, commit 2b98be3)
- **`preserve_siblings=True` flag** — new kwarg on `chunked_merge` (and exposed via `fast_edit`/`fast_batch_edit` MCP tools) for surgical edits to a single class member without enumerating siblings. The snippet provides a minimal class shell containing only the changing members; unmentioned siblings are carried over from the original. (FASTEDIT-005, commits acd55f2, 333c651, b621370)
- **`BatchEdit.preserve_siblings` field** — threaded through `batch_chunked_merge` for batch-mode per-edit surgical edits.

### Fixed
- **Preserved-gap indent mismatch** — when marker-mode gap lines need re-indentation (e.g. wrapping in try/except), they were being emitted at original indent. Now the indent delta is computed from marker position and applied. (FASTEDIT-001, commit b063141)
- **Two-marker section ambiguity** — sections containing ≥2 markers had ambiguous insertion positions. Now defer to model with semantic context instead of producing wrong deterministic output. (FASTEDIT-002, commit 4d8989c)
- **Context-anchor indent preservation** — context-anchor lines that match between snippet and original at different indents (e.g., snippet wraps the original body in a closure) were emitted at original indent. Now re-indented by per-anchor delta. (FASTEDIT-006, commit 214ffe8)

### Measured
- All improvements were validated against fasteditBench (156 fixtures across 13 languages). End-state: **tier-1 pass rate 100.0% / tier-2 pass rate 100.0% / 1,977 total model tokens / 120 zero-token (pure AST) cases**. See the fasteditBench repo for methodology.

## [0.1.0]
Initial release.

[0.2.3]: https://github.com/parcadei/fastedit/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/parcadei/fastedit/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/parcadei/fastedit/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/parcadei/fastedit/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/parcadei/fastedit/releases/tag/v0.1.0
