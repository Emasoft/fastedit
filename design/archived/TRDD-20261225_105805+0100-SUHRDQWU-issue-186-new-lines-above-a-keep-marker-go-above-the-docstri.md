---
trdd-id: SUHRDQWU
title: Issue 186 new lines above a keep-marker go above the docstring or use strict
column: complete
status: archived
created: 2026-12-25T10:58:05+0100
updated: 2026-12-25T17:40:37+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T10:58:05+0100
implementation-commits: [45120a1, 9d8f642]
---

# Issue 186 new lines above a keep-marker go above the docstring or use strict

GitHub issue 186, https://github.com/Emasoft/fastedit/issues/186

The new lines are put right below the signature. A docstring or a directive counts only as the first statement of a body, so it loses its meaning, with exit code 0.

## Acceptance checklist
- [x] The example of the issue works or is refused with the right reason.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T10:58:05+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T13:28:56+0100 — column → dev by main-agent@fastedit. Code written, tests running
- 2026-12-25 — Result: merged with pull request 191 (95b7cec). The issue examples were run on the merged main through the command line. Full suite on 4023b49: 5,274 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T17:40:37+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 191 and checked on main.
