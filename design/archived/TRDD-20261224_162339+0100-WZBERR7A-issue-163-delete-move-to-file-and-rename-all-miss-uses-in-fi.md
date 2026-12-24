---
trdd-id: WZBERR7A
title: Issue 163 delete, move-to-file and rename-all miss uses in files with bare CR line ends
column: complete
status: archived
created: 2026-12-24T16:23:39+0100
updated: 2026-12-24T19:39:15+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T16:23:39+0100
implementation-commits: [d628b2a]
---

# Issue 163 delete, move-to-file and rename-all miss uses in files with bare CR line ends

GitHub issue 163, https://github.com/Emasoft/fastedit/issues/163

tldr references sees a file whose lines end with a bare CR as one line, so delete, move-to-file and rename-all miss the uses in it, with exit code 0. Give tldr a copy with LF, as the search for files that are not UTF-8 already does (issue 149), and as rename does for a single file.

## Acceptance checklist
- [x] The four cases of the issue give the result that the same files give with LF, and the line ends stay.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-24T16:23:39+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T18:43:56+0100 — column → dev by main-agent@fastedit. same pull request as issue 150
- 2026-12-24T19:39:15+0100 — COMPLETE by main-agent@fastedit. pull request 166 is merged.
