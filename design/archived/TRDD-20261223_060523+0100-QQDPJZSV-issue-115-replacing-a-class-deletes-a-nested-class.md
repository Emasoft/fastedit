---
trdd-id: QQDPJZSV
title: Issue 115 replacing a class deletes a nested class
column: complete
status: archived
created: 2026-12-23T06:05:23+0100
updated: 2026-12-23T09:46:38+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T06:05:23+0100
---

# Issue 115 replacing a class deletes a nested class

GitHub issue 115. The guard of issue 106 compares only the direct methods of a class. A snippet that leaves out a nested class, or a method inside one it keeps, deletes it with exit 0; the MCP tools do so when the snippet has no method. Plan: compare nested types as well, and look inside those that stay; count members per name, so that a lost overload or a second type of the same name is seen; name each lost member with its path. Not covered: a nested enum in C#, which fastedit does not list; a lost member with an unrelated new one of the same kind, which reads as a rename; fields. Comes before issue 111.

## Approval log

- 2026-12-23T06:05:23+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T09:46:38+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- Done in _refuse_lost_methods: methods and nested types are compared separately, by count per name, also inside nested types that stay. 15 of the new tests fail on the old code. 1254 distinct random edits in ten languages, CLI: no complete snippet changed its result, 438 of the 717 runs that lost a member and were written before are refused now, 75 still lose one beside an unrelated new one. The library refuses all these snippets before the guard, so for the MCP tools only the tests count.
- A deliberate merge of several overloads, or of several clauses of an Elixir function, into fewer is refused as well when no other member is new. The refusal names the way to remove one.
- Corrected figures: 717 CLI runs lost a member and were written before; 438 of them are refused now, 204 are renames, 75 lose one beside an unrelated new one. The comparison calls a snippet complete by nearly the same count as the guard, so it only shows that snippets that keep every name are not refused. Overloads were compared in six languages, nested types in nine. The MCP tools refuse a snippet that holds a method before the guard; tests cover an inner method and a setter there. Full suite at 31a65f6: 3961 passed, 0 failed, 41 skipped, 64 deselected.
- Review of pull request 119: nested classes with one name were compared by position, so swapping two branches was refused. They are compared as one group (4c88036). That commit opened a hole, found by rereading and closed in the next one: a renamed nested class hid a method lost in another. A renamed nested type must now keep its members too. 667 random edits with same-named nested classes and an id per member: no complete edit refused (31a65f6 refused 2), 196 of 373 losses written (31a65f6 185): a member lost in one class and a new one in another of the same name reads as a rename.
- Second review, by a Sonnet subagent, of 4c88036 and 5ddfea4 (reports_dev/sonnet-worker/20261223_073127+0100-review-088ec21-5ddfea4.md). Fixed with tests: one new method could stand for two lost ones when two nested classes were renamed; a chain of renames was refused; many renamed nested classes took minutes; a C or C++ field of a struct type counted as a nested type; a namesake on the same line hid a nested type; the refusal recommended a delete that cannot find the member, it now gives the lines. The members are worked out in one pass per file. Not fixed: types that fastedit does not list (C++ enum and union, Java and C# record, C# enum). Two nested classes that swap their names are refused.
- 1979f75 compared all nested classes at once after a rename, so a new method in the renamed class hid one lost in a class that stayed; 5ddfea4 had refused that. Fixed: when a name is missing from the whole, a class whose name stays is compared alone. All 33824 small cases (two nested classes with up to two methods, any snippet with up to two) were run on four versions: no loss is written that 5ddfea4 or 1979f75 refused, and none at all without a new method; 112 complete ones are refused, all move a method between nested classes that keep their names. The C and C++ rule is limited to the inside of a class: at the top level it had taken forward declarations away as symbols. Open: two classes on one line, where the symbol map drops a second method of the same name; a renamed nested class is named as lost too when the number of classes drops.
- Third review by the same subagent, of 5ddfea4 to 536ff57 (reports_dev/sonnet-worker/20261223_081246+0100-review-5ddfea4-head.md). Fixed with tests: a rename anywhere let a class that stays hand its method to another one, which hides a lost __init__; the refusal could name, or tell to delete, a namesake of the lost member; a long list is cut after ten. The comparison of all classes at once is gone, which makes the code shorter. All 33824 small cases: nothing is written that 5ddfea4, 1979f75 or 536ff57 refused; 560 complete ones are refused: 336 move a method out of a nested class whose name stays, 224 out of a renamed one into one whose name stays; 10488 with a lost and a new method are written; 580 that 088ec21 refused are written, all with a new method. Known and left: Ruby classes closed and followed by a method on one line, a C++ forward declaration in a class can be dropped, C types inside an anonymous struct are not seen.
- After aa9528b: no command is recommended when the lost member shares a line with a neighbour, and the refusal says that a moved member or a rename to a name in use needs an edit of its own; the chain of renames works in two edits, tested. The small cases cover Python, two nested classes and one level only. Open: two overloads on one line, of which the symbol map keeps one, still get a delete command.
- Fourth review, of 536ff57 to e4d7e00 (reports_dev/sonnet-worker/20261223_090556+0100-review-536ff57-head.md): no new written loss. Fixed with tests: a crash and a wrong class name when members share a line, one loss listed twice; the advice says that delete removes whole lines. Left: time doubles with each level of nested classes in which one is renamed to a name in use, 11.5 s at 18 levels; the advice does not see fields or a neighbour of the outer class on the same line; three random edits that 5ddfea4 refused are written, each with a new member in another renamed class.
- 3885543 could hide a second loss: two classes that each lose a method of one name were listed as one. Fixed: the entry that names more members stays. Checked in all small cases: no lost name is missing from a list, and never fewer losses are listed than there are when no method is new. What stays open is in its own GitHub issue.
- Merged as pull request 119 at bbe7a68. Full suite there 3986 passed, 0 failed, 41 skipped, 64 deselected. What stays open is GitHub issue 120.

## Acceptance checklist

- [x] a nested type or a method inside one that the snippet leaves out is refused and named, in the CLI and the MCP tools, with tests
- [x] full suite passes, pull request reviewed and merged
