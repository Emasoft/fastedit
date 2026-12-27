---
trdd-id: BCK0V09K
title: Issue 194 a method with text behind its parameters goes to the merge model
column: complete
status: archived
created: 2026-12-26T03:35:33+0100
updated: 2026-12-26T22:23:25+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T03:35:33+0100
implementation-commits: [9ae5b61, b7578a0]
---

# Issue 194 a method with text behind its parameters goes to the merge model

GitHub issue 194, https://github.com/Emasoft/fastedit/issues/194. The check for the signature knows only some forms of a line, so the old signature is put above the new one. Done when the parser decides and no model is asked, with tests.

## Approval log

- 2026-12-26T03:35:33+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26 — Result: merged with pull request 200 (e28c25d). The parser decides whether the snippet defines the target. batch-edit and multi-edit write the example without the model. 17 of the 20 new tests fail on 3c06c70. Open: a class or variable with the name of the function (issue 197).
- 2026-12-26T22:23:25+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 200 (e28c25d); example checked on main; full suite clean on b7578a0.

## Acceptance checklist

- [x] The example of the issue gives the expected result on main with the real command.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
