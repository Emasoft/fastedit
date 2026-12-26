---
trdd-id: 95JTAJ0D
title: Issue 190 a changed method without a body is doubled beside a keep-marker
column: complete
status: archived
created: 2026-12-25T15:38:23+0100
updated: 2026-12-26T06:32:54+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T15:38:23+0100
implementation-commits: [4e55680]
---

# Issue 190 a changed method without a body is doubled beside a keep-marker

GitHub issue 190, https://github.com/Emasoft/fastedit/issues/190

The parser lists such a method neither as a method nor as a field, so the step of issue 127 does not know it, and the text match adds the new line. The fix is written together with issue 188.

## Acceptance checklist
- [x] The example of the issue works or is refused with the right reason.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T15:38:23+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26 — Result: merged with pull request 195 (3c06c70). In the Rust trait of the issue only the new line is left. The tests are in test_issue188_go_types.py.
- 2026-12-26T06:32:54+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 195 (3c06c70); example checked on main; full suite clean on bd312be.
