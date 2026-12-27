---
trdd-id: MM2VYCJS
title: Issue 208 test_output_integrity fails when another test file imported the engine modules first
column: complete
status: archived
created: 2026-12-27T05:22:07+0100
updated: 2026-12-27T08:56:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T05:22:07+0100
implementation-commits: [2487f19]
---

# Issue 208 test_output_integrity fails when another test file imported the engine modules first

GitHub issue Emasoft/fastedit#208. The test file must not depend on which test files ran before it. Fixed in 2487f19.

## Acceptance

- [x] test_issue12_large_symbol.py followed by test_output_integrity.py passes
- [x] The full suite passes on the commit that is merged
- [x] The issue has a comment with the result and is closed

## Approval log

- 2026-12-27T05:22:07+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 213 (efb73bc). The two files give 89 passed in that order.
- 2026-12-27T08:56:26+0100 — COMPLETE by main-agent@fastedit. merged in pull request 213, the example was checked on main.
