---
trdd-id: JVWT0DK6
title: Issue 144 delete leaves wrong blank lines for the last symbol of a class or a file
column: complete
status: archived
created: 2026-12-24T00:21:22+0100
updated: 2026-12-25T11:43:27+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T00:21:22+0100
implementation-commits: [17aa6fa]
---

# Issue 144 delete leaves wrong blank lines for the last symbol of a class or a file

GitHub issue 144, https://github.com/Emasoft/fastedit/issues/144

The helper of issue 136 decides which gap stays.

## Acceptance checklist
- [x] The examples of the issue give the expected result.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T00:21:22+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 184 (0a6f0e3). Full suite on 234937e: 5,068 passed, 0 failed, 43 skipped, 64 deselected. The example of the issue works on merged main.
- 2026-12-25T11:43:27+0100 — COMPLETE by main-agent@fastedit. Fixed by pull request 184, example of the issue tried on merged main.
