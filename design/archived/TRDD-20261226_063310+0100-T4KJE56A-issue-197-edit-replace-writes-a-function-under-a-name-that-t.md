---
trdd-id: T4KJE56A
title: Issue 197 edit --replace writes a function under a name that the file already has
column: complete
status: archived
created: 2026-12-26T06:33:10+0100
updated: 2026-12-27T03:13:01+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-26T06:33:10+0100
implementation-commits: [4e48400, 6d1dad6, e2dfaa4]
---

# Issue 197 edit --replace writes a function under a name that the file already has

GitHub issue 197, https://github.com/Emasoft/fastedit/issues/197

A snippet with one function under another name is taken for a rename without a look at the names of the file. Replacing a with a function b leaves two functions b; replacing a with its own inner function deletes a. Both with exit code 0 on 95b7cec.

## Acceptance checklist
- [x] Both examples of the issue are refused, and the message names the symbol that the snippet probably means.
- [x] A language with overloads may still have the same name with other parameters.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-26T06:33:10+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-26T23:02:14+0100 — column → dev by main-agent@fastedit. Work started
- 2026-12-27 — Result: merged in pull request 203 (e621b4a). Both examples are refused by the real command. The review found two gaps, fixed in 6d1dad6. Full suite on e2dfaa4 5,810 passed, 0 failed.
- 2026-12-27T03:13:01+0100 — COMPLETE by main-agent@fastedit. merged in pull request 203, examples checked on main.
