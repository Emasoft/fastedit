---
trdd-id: D3VS4VU9
title: Issue 175 move-to-file changes the import of a function with the same name from another module
column: complete
status: archived
created: 2026-12-25T03:37:17+0100
updated: 2026-12-25T06:49:59+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T03:37:17+0100
implementation-commits: [9378fb5, eacf4aa, b1be5cb, cc2ae46, 89ce3a9]
---

# Issue 175 move-to-file changes the import of a function with the same name from another module

GitHub issue 175, https://github.com/Emasoft/fastedit/issues/175

An import of a function with the same name from another module is changed to the target. Only an import that leads to the source file may be changed. When that cannot be decided, list the file for manual review. Look at every language whose imports name the symbol.

## Acceptance checklist
- [x] The examples of the issue keep their import and their result, in Python and TypeScript.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T03:37:17+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T04:23:32+0100 — column → dev by main-agent@fastedit. same pull request as issues 169 and 173
- 2026-12-25 — Result: merged with pull request 177 (07ec84e). The examples of issue 175 keep their import and their result on main. The suite on b1be5cb had 1 failure (a BOM before the import), corrected in cc2ae46; the review of the pull request found three more cases, corrected in 89ce3a9. Full suite on 89ce3a9 after the merge: 4,771 passed, 0 failed.
- 2026-12-25T06:49:59+0100 — COMPLETE by main-agent@fastedit. Merged in pull request 177, suite green, issue closed.
