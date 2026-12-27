---
trdd-id: XEZ1A9ED
title: Issue 218 edit ends in a traceback when the encoding of the file does not have a new character
column: complete
status: archived
created: 2026-12-27T08:56:29+0100
updated: 2026-12-27T21:11:05+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T08:56:29+0100
implementation-commits: [d6c7f45]
---

# Issue 218 edit ends in a traceback when the encoding of the file does not have a new character

GitHub issue Emasoft/fastedit#218.

## Acceptance

- [x] Each command that writes a file ends such a refusal with one line that starts with Error.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T08:56:29+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 226 (1998c08). Full suite on 26df68b: 6,371 passed, 0 failed. The examples were checked on main.
- 2026-12-27T21:11:05+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 226, full suite green, examples checked on main.

## Findings

- 2026-12-27: multi-edit writes the files before the one that cannot be written, although its help promises that nothing is written on any failure. The check of all files comes before the first write.
