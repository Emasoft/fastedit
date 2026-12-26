---
trdd-id: TAZCVCY9
title: Issue 187 YAML a comment right above a key counts as part of the key above
column: complete
status: archived
created: 2026-12-25T12:12:36+0100
updated: 2026-12-25T17:40:56+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T12:12:36+0100
implementation-commits: [9381634]
---

# Issue 187 YAML a comment right above a key counts as part of the key above

GitHub issue 187, https://github.com/Emasoft/fastedit/issues/187

The parser ends a YAML key at the next one. Since issue 135 a comment below a blank line is left out, one right below the last value is not. In YAML the entries of a key stand deeper than the key, so a comment in the column of the key belongs to the next one.

## Acceptance checklist
- [x] The example of the issue works or is refused with the right reason.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T12:12:36+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T13:28:58+0100 — column → dev by main-agent@fastedit. Code written, tests running
- 2026-12-25 — Result: merged with pull request 191 (95b7cec). The issue examples were run on the merged main through the command line. Full suite on 4023b49: 5,274 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T17:40:56+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 191 and checked on main.
