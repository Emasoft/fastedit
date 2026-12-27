---
trdd-id: 6CRUCN0D
title: Issue 133 a snippet that changes two functions far apart without a target is refused after calling the model
column: complete
status: archived
created: 2026-12-23T22:15:46+0100
updated: 2026-12-27T08:55:34+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T22:15:46+0100
implementation-commits: [02fb362]
---

# Issue 133 a snippet that changes two functions far apart without a target is refused after calling the model

GitHub issue 133, https://github.com/Emasoft/fastedit/issues/133

Several function chunks each get the whole snippet, and the check of each chunk asks for the new lines of the other one. Reproduced with a stand-in model only.

## Acceptance checklist
- [x] Each chunk gets its own part of the snippet, or the edit is refused before the model is called with a way that works.
- [x] A misplaced line in an edit with several chunks is refused, with a test, as the review of pull request 76 asked.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T22:15:46+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 213 (efb73bc). The example is refused before the model is called. A misplaced line is covered by test_a_line_in_the_wrong_place_is_not_written_beside_an_import. What is left is issue 209.
- 2026-12-27T08:55:34+0100 — COMPLETE by main-agent@fastedit. merged in pull request 213, the example was checked on main.

## STATE — 2026-12-23

- The first title said always, which was too broad. Functions that share one chunk are written. Only functions far enough apart to form two chunks are refused. 30 runs with a stand-in model, Python only. Not covered: one chunk passes and the other is rejected.
