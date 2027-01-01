---
trdd-id: DUZQXQ1E
title: Issue 198 Scala, Lua and other files of the all-grammars extra are edited without their grammar
column: complete
status: archived
created: 2026-12-26T06:33:14+0100
updated: 2027-01-01T12:44:28+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T06:33:14+0100
implementation-commits: [b741412, 4d4dc8d, 2016330, 955fb2d, 07c13fb, 41eaa0e, a443c46, e058de6, 9c0acaf, 34089c0, 4666a9f, 4849517, d21a45e]
---

# Issue 198 Scala, Lua and other files of the all-grammars extra are edited without their grammar

GitHub issue 198, https://github.com/Emasoft/fastedit/issues/198

No file extension leads to the languages of the extra. Such a file is edited as text, with the symbols of tldr and without a syntax check. On 3c06c70 a complete new Scala function with a comment above the old one keeps the old lines, with exit code 0.

## Acceptance checklist
- [x] With the extra installed, the extensions of its languages lead to their grammar.
- [x] Without it, the user is told that the grammar is missing.
- [x] The Scala examples of the issue give the expected result, and one replace per language of the extra is tried with the real command.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-26T06:33:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 231 (efde349); the examples were run on that commit. Full suite on 1a744e6, the same files: 6,515 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T12:44:28+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Plan

- 2026-12-27 — One commit per step. Part 1: Scala (.scala .sc .sbt), Lua (.lua) and GraphQL (.graphql .graphqls .gql) get their grammar when it is installed. fastedit knows their symbols already.
- Without the grammar the file is edited as text, as before, and the answer of the command line and of the MCP tools says that the syntax was not checked and names the extra.
- Then one step each: Perl, Zig, HCL, Nix, Julia, Make. Each step says which definitions are symbols, where they end, and which forms are left out. Julia has no name field, so it needs a function that finds the name. The node of a Make rule can hold the rules below it, so its end has to be defined first. The file names Makefile and GNUmakefile belong to Make.
- Svelte gets the syntax check only. The functions in its script would need a second grammar.
- Not changed: the hook that blocks the built-in Edit tool, and the files that a rename searches.

## Pass values, set before the measurement

- Whole replacement of a symbol, 100 random edits per language on real files, by the real route of the command: every line outside of the symbol stays byte for byte, in all of them.
- At least 90 of the 100 are written without the merge model. The rest is refused or goes to the model, and none is written wrong.
- Files that a grammar reads without an error: at most 2 of 100 valid edits are refused by the syntax check.

## Findings

- 2026-12-27 — Real files read without an error: Lua 60 of 60, Perl 60 of 60, Zig 57 of 60, Make 28 of 34, Scala 61 of 61, Julia 78 of 80, Svelte 24 of 24, GraphQL 9 of 10, HCL 63 of 63, Nix 147 of 150.
- 2026-12-27 — With the real command, replacing a commented Scala or Lua function wrote the old and the new line, exit code 0. A GraphQL type was refused, because its end was not known.
- 2026-12-27 — The decision not to detect these files, and its test in test_grammar_resolver.py, are changed on purpose: they lead to the wrong edits above.
- 2026-12-27 — Part 1 measured, draft: right without the model Scala 299 of 300 (three seeds), Lua 100, GraphQL 100, Kotlin as yardstick 100. None written wrong. One Scala edit was refused, to keep a lost member. The first try had 5 of 100 valid Scala edits refused, because a function without braces reached into the next definition; the end of a symbol is corrected for that. GraphQL was measured on one schema only.
- 2026-12-27 — Part 1 is b741412 and 4d4dc8d, Perl, HCL and Zig are 2016330. Without the model right: Scala, Lua, GraphQL 200 of 200 each, Perl 300 of 300, HCL 200 of 200, Zig 100 of 100. Names that occur twice in a file were left out of this measurement.
- 2026-12-27 — The samples are narrow: Perl from macOS, Zig from its own library, HCL from one Terraform module. No .tfvars and no .hcl file was measured, and .pl can also be Prolog.
- 2026-12-27 — Left out as symbols: Perl packages and subs without a name, Zig constants, error sets, tests and the functions of a type that a function returns, blocks inside of an HCL block.
- 2026-12-27 — The grammars of Perl and Zig misread some valid code. 7 of 25,780 symbols are refused by name for that, 4 of them had a wrong end.
- 2026-12-27 — Replaces the entry about 7 of 25,780 symbols: judged by PPI, a parser of its own, 6 of 31,625 Perl subs of macOS had a wrong end. One of them got through 2016330, because the error of the grammar stood below the sub. Now all 6 are refused, with 65 right ones. In Zig 1 wrong symbol of 16,268 is refused, with 38 right ones.
- 2026-12-27 — Measured again on 955fb2d: 200 of 200 replacements right for Perl, HCL and Zig. Files with a syntax error and names that occur twice are left out there.
- 2026-12-28 — Nix is e058de6, Julia 9c0acaf, Make and Svelte 34089c0. Replacements right without the model: Nix 400 of 400, Julia 200 of 200, Make 213 of 213. None written wrong in any of the ten languages.
- 2026-12-28 — In Julia 47 percent of the symbols of the samples share their name, because a function is defined for several types. They are refused with their lines. In Make all 53 wrong ends of the parser are refused, and no right one.
- 2026-12-28 — Left out: Julia modules, callable objects and generated names, Make rules with several targets, variables and define, the functions of a Svelte file.
- 2026-12-28 — The Nix grammar misreads 63 of 765 files of nixos-hardware, and the Make grammar 18 of 99. fastedit does not check the syntax there, as for each file that had an error before.
- 2026-12-28 — Replaces the entry about ten languages: nine were measured. In a Svelte file only the syntax is checked; --replace and delete find no function there and change nothing.
- 2026-12-28 — Replaces the entry about wrong ends in Make: 1,540 rules where the parser and the tabs agree, 53 where they disagree and that are refused. A script sorted them by their full text: in 50 a conditional stands first below the end by tabs, and the parser takes it into the rule. The other 3 were read: 2 end too early, and 1 differs by a line that holds only a tab, so its end was right. The tabs are a judge of my own; make was not run, because it would run the shell calls of downloaded files. 7 edits that the grammar calls invalid were left out of the 213; those read again are legal for make but expand to nothing, and are refused.
- 2026-12-28 — Two faults found in Julia and corrected. 4666a9f: a new documentation text was refused or stood beside the old one; 200 of 200 are right now. 4849517: a type with a const field reached over the functions below it, 551 lines in one case, and delete took them; such a type is refused now. The first look at the later ends had listed only 20 of 182, which is why it was missed.
- 2026-12-28 — All later ends were judged again: Julia 182, 2 of them wrong and refused; Nix 83, Scala 12, Lua 3 and Terraform 1, none wrong. Julia measured again on 4849517: 200 of 200 replacements right. Of 400 deletions 286 are right, 109 are refused because the name occurs more than once, 3 were the only symbol of the file, and 2 differ from the judge, which stops at a signature over several lines; those 2 are right on reading.
- 2026-12-28 — The full suite on 53c0568 had 1 failure of 6,480 tests: test_issue179 took a Makefile as the example of an unknown file name. Changed on purpose in d21a45e. Only the tests of this issue had been run before 34089c0.
