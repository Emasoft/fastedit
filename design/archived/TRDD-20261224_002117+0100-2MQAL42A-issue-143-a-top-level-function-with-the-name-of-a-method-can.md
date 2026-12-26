---
trdd-id: 2MQAL42A
title: Issue 143 a top-level function with the name of a method cannot be addressed
column: complete
status: archived
created: 2026-12-24T00:21:17+0100
updated: 2026-12-26T06:27:58+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T00:21:17+0100
implementation-commits: [90880af, 4e55680, f7c9c4b]
---

# Issue 143 a top-level function with the name of a method cannot be addressed

GitHub issue 143, https://github.com/Emasoft/fastedit/issues/143

Tried with delete only.

## Acceptance checklist
- [x] The examples of the issue give the expected result.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T00:21:17+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T06:27:37+0100 — column → dev by main-agent@fastedit. Work done with pull request 195
- 2026-12-26 — Result: merged with pull request 195 (3c06c70). NAME@top names the top-level symbol; the example works on main; 44 of the 53 new tests fail on 95b7cec.
- 2026-12-26T06:27:58+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 195 (3c06c70); examples checked on main; full suite clean on bd312be.
