---
trdd-id: OOF6C02J
title: Name the literal-snippet flag when a decorator snippet is read as a path
column: dev
status: tasked
created: 2026-12-11T07:54:53+0100
updated: 2026-12-11T22:26:13+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-11T07:54:53+0100
implementation-commits: [1ca33fe, 6789b87]
---

# Name the literal-snippet flag when a decorator snippet is read as a path

GitHub issue 67. The error is a raw File name too long.

## Approval log

- 2026-12-11T07:54:53+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-11T10:24:53+0100 — column → dev by main-agent@fastedit.

## Acceptance checklist

- [x] A multi-line snippet starting with @ names --snippet-is-literal and --snippet -
- [x] A single-line @name that is not a file names the literal flag
- [ ] Shipped in a release after the full test suite
