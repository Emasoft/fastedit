---
trdd-id: G05ILGO0
title: Issue 193 a comment above a complete new function keeps old lines
column: complete
status: archived
created: 2026-12-26T03:35:26+0100
updated: 2026-12-26T11:36:04+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T03:35:26+0100
implementation-commits: [9ae5b61, 3494f02, b7578a0]
---

# Issue 193 a comment above a complete new function keeps old lines

GitHub issue 193, https://github.com/Emasoft/fastedit/issues/193. The rule for a whole function expects the signature as the first line of the snippet. A second doc comment also stays beside the old one. Done when the function is replaced whole in every supported language and one doc comment is left, with tests.

## Approval log

- 2026-12-26T03:35:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26 — Result: merged with pull request 200 (e28c25d). What stands above the signature belongs to the function, and a new doc comment replaces the old one in nine more languages, which changes a default. 98 of the 104 new tests fail on 3c06c70. Open: Scala files (issue 198) and a repeated comment above an attribute (issue 199).
- 2026-12-26T11:36:04+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 200 (e28c25d); example checked on main; full suite clean on b7578a0.

## Acceptance checklist

- [x] The example of the issue gives the expected result on main with the real command.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
