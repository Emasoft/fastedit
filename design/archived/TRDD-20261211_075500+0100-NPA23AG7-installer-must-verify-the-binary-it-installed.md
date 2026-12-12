---
trdd-id: NPA23AG7
title: Installer must verify the binary it installed
column: complete
status: archived
created: 2026-12-11T07:55:00+0100
updated: 2026-12-12T12:41:43+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-11T07:55:00+0100
implementation-commits: [75ca107, ec4a589]
---

# Installer must verify the binary it installed

GitHub issue 69. It checks whichever fastedit wins on PATH. Also silence the pip externally-managed error.

## Approval log

- 2026-12-11T07:55:00+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-11T10:24:57+0100 — column → dev by main-agent@fastedit.
- 2026-12-12T12:41:43+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] The post-install check also runs the binary uv installed
- [x] pip uninstall runs only when pip has the package
- [x] Shipped in a release after the full test suite
