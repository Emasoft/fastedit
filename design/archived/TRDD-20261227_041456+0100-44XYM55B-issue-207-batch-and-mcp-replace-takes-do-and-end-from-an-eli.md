---
trdd-id: 44XYM55B
title: Issue 207 batch and MCP replace takes do and end from an Elixir function when only its new body is given
column: complete
status: archived
created: 2026-12-27T04:14:56+0100
updated: 2026-12-27T08:56:19+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T04:14:56+0100
implementation-commits: [fe478e1, 6a665f3, f4218be]
---

# Issue 207 batch and MCP replace takes do and end from an Elixir function when only its new body is given

GitHub issue 207 on Emasoft/fastedit. The batch-edit command writes the broken file with exit code 0. The first line put above the body ended before do, and the check for a complete function counts brackets only.

## Approval log

- 2026-12-27T04:14:56+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 213 (efb73bc). The example goes to the merge model.
- 2026-12-27T08:56:19+0100 — COMPLETE by main-agent@fastedit. merged in pull request 213, the example was checked on main.

## Acceptance checklist

- [x] The example of the issue keeps do and end, or the model is asked.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
