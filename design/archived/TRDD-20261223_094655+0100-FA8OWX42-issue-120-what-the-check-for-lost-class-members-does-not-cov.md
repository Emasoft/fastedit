---
trdd-id: FA8OWX42
title: Issue 120 what the check for lost class members does not cover
column: complete
status: archived
created: 2026-12-23T09:46:55+0100
updated: 2026-12-26T06:34:17+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T09:46:55+0100
implementation-commits: [4e55680]
---

# Issue 120 what the check for lost class members does not cover

GitHub issue 120, the leftovers of issue 115. The largest: a class snippet that loses a method and adds an unrelated one is written, because it reads as a rename. Also: advice that deletes a neighbour on the same line, complete classes refused after a move or a chain of renames, types that fastedit does not list, time that doubles per nested level in an extreme case.

## Approval log

- 2026-12-23T09:46:55+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T17:42:15+0100 — column → dev by main-agent@fastedit. Work started
- 2026-12-26 — Result: merged with pull request 195 (3c06c70). A class that loses a method and gains another is written with a note that names what is gone; a lost nested enum is refused. The two points of 2026-12-23 in the STATE block: an impl or extension no longer replaces the type; a class snippet of fields only can still go to the merge model in the library, by decision.
- 2026-12-26 — The five points: 1 written with a note by decision, because it can be a rename; 2 the message names the line that holds other code; 3 written by edit, still refused by batch-edit and the MCP tools; 4 nested enum, record and union are symbols; 5 the time no longer doubles per level. 37 of the 47 new tests fail on 95b7cec.
- 2026-12-26T06:34:17+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 195 (3c06c70); examples checked on main; full suite clean on bd312be.

## STATE — 2026-12-23

- Two more points from the work on issue 111. A class snippet without any method that loses a method or nested type can still go to the model in the library (28 of 86 Python and 86 of 86 Java small cases, unchanged by issue 111); left there because a snippet of fields only is also the way to change a field, and the merge validator checks what the model returns, which was not tried on these cases. On the command line a Rust impl deletes the struct it replaces (comment on issue 120).

## Acceptance checklist

- [x] Each of the five points of the issue works, is refused with the right reason, or stays as it is by a decision written here.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
