---
trdd-id: 6CPICCQE
title: Issue 185 a keep-marker beside a changed key or field keeps the old one too
column: complete
status: archived
created: 2026-12-25T10:57:59+0100
updated: 2026-12-25T17:40:19+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T10:57:59+0100
implementation-commits: [c207db8, 45120a1]
---

# Issue 185 a keep-marker beside a changed key or field keeps the old one too

GitHub issue 185, https://github.com/Emasoft/fastedit/issues/185

The text match treats the changed line as a new one, so a TOML, YAML or CSS key, a field of a Python class, or an assignment stands in the file twice, with exit code 0. Work together with issue 127, which has the same cause.

## Acceptance checklist
- [x] The example of the issue works or is refused with the right reason.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T10:57:59+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T13:28:54+0100 — column → dev by main-agent@fastedit. Code written, tests running
- 2026-12-25 — Result: merged with pull request 191 (95b7cec). The issue examples were run on the merged main through the command line. Full suite on 4023b49: 5,274 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T17:40:19+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 191 and checked on main.
