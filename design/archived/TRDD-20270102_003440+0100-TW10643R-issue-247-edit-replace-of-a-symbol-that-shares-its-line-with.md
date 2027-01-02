---
trdd-id: TW10643R
title: Issue 247 edit --replace of a symbol that shares its line with other code deletes that code
column: complete
status: archived
created: 2027-01-02T00:34:40+0100
updated: 2027-01-02T12:03:54+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-02T00:34:40+0100
implementation-commits: [a6a601f, d2849eb, e7d8792]
---

# Issue 247 edit --replace of a symbol that shares its line with other code deletes that code

## Approval log

- 2027-01-02T00:34:40+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T02:37:29+0100 — column → dev by main-agent@fastedit.
- 2027-01-02T05:33:13+0100 — column → testing by main-agent@fastedit.
- 2027-01-02T12:03:54+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/247. What it expects holds, and the results of other edits stay the same.

## Checks

- [x] The new tests pass, and they fail on the code before
- [x] The full suite passes on the commit that is merged
- [x] The commit is on main

## Design

Measured on 2027-01-02 on 3,206 real files with 51,846 symbols, before the merge of the agent's fix (shared_lines.py): no symbol is flagged in Python, Rust, Go, Swift, Lua, PHP and TSX, 0.45 percent in TypeScript, 3.3 in Java, 8.9 in JavaScript, most of them a statement with several names, which is right. Wrongly flagged, to correct before the merge: Ruby 'private def f' and a definition with 'if' or 'unless' behind it, and C++ 'extern "C"' before a function. These wrappers belong to the definition when they end with it.
Corrected: there are three kinds of false alarm, not two. All 730 flagged C and 129 C++ symbols were read. The third kind is text that the grammar could not read, mostly behind a macro, as in 'const_reference operator [] (int n) const'. Text inside of an ERROR node is no proof of other code, so such an edit has to work as before. PHP (100 symbols), Kotlin (9), Scala (10) and Elixir (4) were too few to say anything. The check for --after (refuse_insert_below) was not measured yet.
Also before the merge: find_import_block returns no span, so the check skips the imports of Java, Go and the other languages that it serves; give it the span of the first and last import. Known limit of the fix: Swift 'let q = 1, r = 2' loses r with exit code 0, as before.
Supersedes the rule in the entry above about ERROR nodes: that was too wide, a delete took real code beside a symbol again in three of four files with a syntax error. The rule that goes in covers only a declaration in front that the grammar had to end itself (a missing semicolon behind an unknown macro). All ten parts, 51,846 symbols, flagged on the first draft, after the repairs of the second agent, and with the final code: C++ 129, 101, 41; C 730, 730, 684; Ruby 22, 4, 0; JavaScript 210, Java 37 and TypeScript 10 unchanged; none in Python, Rust, Go, Swift, Lua, PHP and TSX. 667 of the 684 in C are in files that end in .h, and 679 in files that the grammar cannot read. The 210 in JavaScript were not read one by one.
The second agent's final version and the corrections of the main agent are merged. Scan of that code on the same 51,846 symbols: one new flag, right (Go 'var a, b, c'), nine refusals of --after less, all needless ones. It stays a limit that a partial --replace or one with a keep-marker is refused when the first line of the symbol holds real other code, as in 'class C { int a() {'; the code before applied it.
Corrected: not all nine refusals of --after that fell away with the second agent's version were needless. Five were right: the code goes on in the next line, as in a class head before its brace or 'sizeof(a) <='. Two rules bring that back: refuse when the statement goes on below, and when the grammar could not read the code behind and the line does not end with ; or }. Scan of the final code: 16 new refusals, read with the line below each, 12 right and 4 at '} // namespace x'. On main --after writes between a class head and its brace there.

## Execution checks

- 2027-01-02: merged with pull request 266 (merge commit e7d8792, head 7d75eb1, tree of main equal to the tested commit). Full suite on 7d75eb1: 7651 passed, 0 failed. Fourth bot review 5/5 without a finding. Issue replay through the command on 7d75eb1 does what the issue expects. Real-file scan on 7d75eb1: 51,846 symbols, no error row, 983 flagged and 277 refusals of --after, the same rows as the scan before. 17 programs with two definitions on a line, built and run: replace right in all 17.
