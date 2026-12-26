---
trdd-id: TO7DNBKC
title: Issue 189 batch-edit and multi-edit report an applied edit when nothing changed
column: complete
status: archived
created: 2026-12-25T14:03:45+0100
updated: 2026-12-26T06:29:42+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T14:03:45+0100
implementation-commits: [c2badef]
---

# Issue 189 batch-edit and multi-edit report an applied edit when nothing changed

GitHub issue 189, https://github.com/Emasoft/fastedit/issues/189

edit says that nothing changed since issue 16. batch-edit and multi-edit print that they applied the edit, with exit code 0 and the file unchanged.

## Acceptance checklist
- [x] The example of the issue works or is refused with the right reason.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T14:03:45+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T14:38:03+0100 — column → dev by main-agent@fastedit. Code and tests written in a scratch copy
- 2026-12-26 — Result: merged with pull request 195 (3c06c70). batch-edit and multi-edit say that nothing changed; both new tests fail on 95b7cec.
- 2026-12-26T06:29:42+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 195 (3c06c70); examples checked on main; full suite clean on bd312be.
