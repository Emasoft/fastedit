---
trdd-id: DM0JN7Q0
title: Issue 222 line edits write a file that does not parse any more
column: complete
status: archived
created: 2026-12-27T13:01:10+0100
updated: 2026-12-27T21:10:47+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T13:01:10+0100
implementation-commits: [a0f6220]
---

# Issue 222 line edits write a file that does not parse any more

GitHub issue Emasoft/fastedit#222.

`edit --lines FROM:TO --delete`, `--insert-after` and `--insert-before` do not call the check that the other line edits call, so they write a file that no longer parses, with exit code 0.

## Plan

- The three edits call `_hermetic_write_gate`. The refusal names `lines-edit` for two lines that are valid only together.
- Also refused then: an edit that changes nothing, which was reported as a success.

## Acceptance

- [x] The six cases of the issue give the same answer for the same change.
- [x] A file that did not parse before can still be edited.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T13:01:10+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 226 (1998c08). Full suite on 26df68b: 6,371 passed, 0 failed. The examples were checked on main.
- 2026-12-27T21:10:47+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 226, full suite green, examples checked on main.
