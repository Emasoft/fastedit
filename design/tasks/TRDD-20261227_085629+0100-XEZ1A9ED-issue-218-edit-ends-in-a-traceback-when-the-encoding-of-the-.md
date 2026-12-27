---
trdd-id: XEZ1A9ED
title: Issue 218 edit ends in a traceback when the encoding of the file does not have a new character
column: todo
status: tasked
created: 2026-12-27T08:56:29+0100
updated: 2026-12-27T20:26:38+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T08:56:29+0100
implementation-commits: [d6c7f45]
---

# Issue 218 edit ends in a traceback when the encoding of the file does not have a new character

GitHub issue Emasoft/fastedit#218.

## Acceptance

- [ ] Each command that writes a file ends such a refusal with one line that starts with Error.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T08:56:29+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Findings

- 2026-12-27: multi-edit writes the files before the one that cannot be written, although its help promises that nothing is written on any failure. The check of all files comes before the first write.
