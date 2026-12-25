---
trdd-id: SNUKDIT5
title: Issue 171 a second documented declaration in the snippet is refused with a misleading message
column: complete
status: archived
created: 2026-12-25T02:21:52+0100
updated: 2026-12-25T08:30:58+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T02:21:52+0100
implementation-commits: [ee7fbc0]
---

# Issue 171 a second documented declaration in the snippet is refused with a misleading message

GitHub issue 171, https://github.com/Emasoft/fastedit/issues/171

edit --replace refuses a snippet that holds the documented target and a second documented declaration, with a message about the documentation prefix. Apply it, or name the second declaration as the reason, as for snippets without comments.

## Acceptance checklist
- [x] The example of the issue is applied, or the message names the second declaration.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T02:21:52+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 181 (c2feedc). The example is applied, on main. Full suite on f93e453: 4,909 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T08:30:58+0100 — COMPLETE by main-agent@fastedit. Merged in pull request 181, suite green, issue closed.
