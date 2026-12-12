---
trdd-id: 9HQL6BP5
title: Install fastedit non-editable so a half-updated clone cannot break it
column: complete
status: archived
created: 2026-12-11T07:54:42+0100
updated: 2026-12-12T12:41:41+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-11T07:54:42+0100
implementation-commits: [adbca74, ec4a589]
---

# Install fastedit non-editable so a half-updated clone cannot break it

GitHub issue 44. The remote installer runs uv tool install --editable on the managed clone.

## Approval log

- 2026-12-11T07:54:42+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-11T10:24:49+0100 — column → dev by main-agent@fastedit.
- 2026-12-12T12:41:41+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] The one-line install builds and installs a copy, not an editable link
- [x] With the managed clone broken on purpose, the installed fastedit still runs
- [x] A reinstall picks up changed source and the install holds every tracked file
- [x] A checkout run stays editable and keeps its warning
- [x] Shipped in a release after the full test suite
