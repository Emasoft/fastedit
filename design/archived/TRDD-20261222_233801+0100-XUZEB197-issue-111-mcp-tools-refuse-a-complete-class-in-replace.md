---
trdd-id: XUZEB197
title: Issue 111 MCP tools refuse a complete class in replace
column: complete
status: archived
created: 2026-12-22T23:38:01+0100
updated: 2026-12-23T14:35:13+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T23:38:01+0100
implementation-commits: [e0fa41f, fa33052, c9bcf1b, b1d0e45, 84212b7, d1766f1]
---

# Issue 111 MCP tools refuse a complete class in replace

GitHub issue 111. Use the lost-method comparison of issue 106 instead of refusing every class snippet that holds a method. Done when the MCP tools write the same complete class as the CLI, with tests.

## Approval log

- 2026-12-22T23:38:01+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T01:47:05+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T02:04:55+0100 — column → todo by main-agent@fastedit.
- 2026-12-23T09:47:08+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T14:35:13+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] the MCP tools write the same complete class as the CLI, with tests; full suite passes

## STATE — 2026-12-23

- The library writes a class snippet with methods when no more methods are missing than new. Only the model path still refuses it, and a snippet with methods beside a keep-marker. This replaces decision 51, made by the main agent in TRDD-DNPINT3Q.
- 462 random class edits in four languages: CLI and library give the same result for 461; one Java edit is refused by the CLI and goes to the model in the library. For a class the success message names a single missing line, because it can be a field.
- Taken out of the branch again (245b883, reverted in c6e6f9c). Open before it returns: a nested class the snippet leaves out must count as lost; one method dropped and another added is written, which the MCP tools refused before; it needs a proposal, because it reverses decision 51. 437 of the 462 edits are distinct.
- New rule, replaces the ones above: through the library, a class snippet with methods is written only when every old method and nested type name is still there, and no more other lines are missing than new. A rename stays refused and points to fast_rename. The earlier plan would have written 300 of 1215 random edits that lose a member; the tools refuse all of them today. Prototype outside the repository, 1074 random edits with fields: 219 of 221 complete edits without a rename written, the other two are Elixir with an attribute named fn, cause not checked; none of 585 with a lost method or nested type written, 2 of them went to the model; 39 lost fields refused by the line rule, 30 more edits that lose a field refused for a rename; 6 written that lose a field and add another. Still to do: a proposal; refuse what cannot be compared before the model is asked; the existing tests, 11 of which failed on an earlier draft; comments and docstrings; compare the lines of each nested type on its own; run fast_rename and then the class edit; a function named like a nested method; both skill files and the changelog; line ranges are already in the refusal.
- Prototype finished outside the repository; it replaces the open points of the entry above. A class snippet with methods no longer goes through the text match, which wrote a lost method and a method twice (the second one on the command line too, issue 121). Lines are compared per nested type, the first line of a type does not count, another kind of definition (Rust struct against impl) and a renamed class are refused, a qualified target such as Outer.C works. 4490 small cases in Python and Java: with a method in the snippet, 480 of 480 complete ones written as sent, 0 of 2668 with a lost method or nested type written, none sent to the model; 328 that lose a field and add another line are written. The Elixir refusals are correct, @fn is not valid Elixir. The Ruby edit that still goes to the model has an invalid class name, the Java one has no method in the snippet; both did so before. Next: proposal, then the change in the repository, both skill files, changelog, full suite, pull request.
- In the repository as d1766f1, not pushed. The success message names every changed line outside the methods, the definition line included. 17 parts of the change taken out one at a time: a test fails for each. Next: full suite, pull request.
- Merged on main with pull request 122, last code commit b1d0e45. Full suite 4092 passed, 0 failed. Follow-ups: issues 121, 123, 124 and points 6 and 7 of issue 120.
