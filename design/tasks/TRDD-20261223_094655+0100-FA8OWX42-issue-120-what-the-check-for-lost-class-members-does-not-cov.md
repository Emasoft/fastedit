---
trdd-id: FA8OWX42
title: Issue 120 what the check for lost class members does not cover
column: dev
status: tasked
created: 2026-12-23T09:46:55+0100
updated: 2026-12-25T17:42:15+0100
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
---

# Issue 120 what the check for lost class members does not cover

GitHub issue 120, the leftovers of issue 115. The largest: a class snippet that loses a method and adds an unrelated one is written, because it reads as a rename. Also: advice that deletes a neighbour on the same line, complete classes refused after a move or a chain of renames, types that fastedit does not list, time that doubles per nested level in an extreme case.

## Approval log

- 2026-12-23T09:46:55+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T17:42:15+0100 — column → dev by main-agent@fastedit. Work started

## STATE — 2026-12-23

- Two more points from the work on issue 111. A class snippet without any method that loses a method or nested type can still go to the model in the library (28 of 86 Python and 86 of 86 Java small cases, unchanged by issue 111); left there because a snippet of fields only is also the way to change a field, and the merge validator checks what the model returns, which was not tried on these cases. On the command line a Rust impl deletes the struct it replaces (comment on issue 120).
