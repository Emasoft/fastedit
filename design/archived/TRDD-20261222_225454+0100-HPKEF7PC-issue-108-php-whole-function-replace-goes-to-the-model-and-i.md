---
trdd-id: HPKEF7PC
title: Issue 108 PHP whole-function replace goes to the model and is refused
column: complete
status: archived
created: 2026-12-22T22:54:54+0100
updated: 2026-12-26T11:35:41+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T22:54:54+0100
implementation-commits: [a8107d2, 9ae5b61]
---

# Issue 108 PHP whole-function replace goes to the model and is refused

GitHub issue 108. Likely cause, not confirmed: the snippet is parsed without the opening PHP tag, so it is not seen as one complete function. Done when the function equals the snippet without a model call, with tests.

## Approval log

- 2026-12-22T22:54:54+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T03:35:39+0100 — column → dev by main-agent@fastedit. Work started
- 2026-12-26 — Result: merged with pull request 200 (e28c25d). A snippet without <?php is read with the PHP grammar that knows no tags. edit and batch-edit write the example without the model. 15 of the 18 new tests fail on 3c06c70.
- 2026-12-26T11:35:41+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 200 (e28c25d); example checked on main; full suite clean on b7578a0.

## Acceptance checklist

- [x] The example of the issue gives the expected result on main with the real command.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
