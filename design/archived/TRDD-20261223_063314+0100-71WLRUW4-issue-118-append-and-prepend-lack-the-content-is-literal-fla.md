---
trdd-id: 71WLRUW4
title: Issue 118 append and prepend lack the content-is-literal flag
column: complete
status: archived
created: 2026-12-23T06:33:14+0100
updated: 2026-12-25T04:13:39+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T06:33:14+0100
implementation-commits: [4b678c5]
---

# Issue 118 append and prepend lack the content-is-literal flag

GitHub issue 118. append reads --content as a file when it names one and tells the user to pass --content-is-literal, but only create has that flag. Give it to append and prepend, with tests. The current code prints the note for append; prepend was not run.

## Approval log

- 2026-12-23T06:33:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T02:51:09+0100 — column → dev by main-agent@fastedit. next cards, pull request 170 is merged
- 2026-12-25 — Result: pull request 176, shared because the changelog lines landed in one commit, merged as 0bd90e7. Suite on 7cc8498: 4,685 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T04:13:39+0100 — COMPLETE by main-agent@fastedit. pull request 176 is merged.

## Acceptance checklist

- [x] append and prepend take the flag and write the text as typed, as create does.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
