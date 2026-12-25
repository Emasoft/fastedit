---
trdd-id: V79UO4YW
title: Issue 139 replacing a YAML key with a name of one or two characters goes to the model
column: complete
status: archived
created: 2026-12-23T23:32:13+0100
updated: 2026-12-25T08:29:31+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T23:32:13+0100
implementation-commits: [24eac5d]
---

# Issue 139 replacing a YAML key with a name of one or two characters goes to the model

GitHub issue 139, https://github.com/Emasoft/fastedit/issues/139

The text match has the right result, then _deterministic_result_unfaithful_reason discards it. The cause is not traced.

## Acceptance checklist
- [x] The example of the issue is written without the model, on the command line and in the library, and a result that really lost a line is still discarded.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T23:32:13+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 181 (c2feedc). The keys a and ab are written without the model, on main. Full suite on f93e453: 4,909 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T08:29:31+0100 — COMPLETE by main-agent@fastedit. Merged in pull request 181, suite green, issue closed.

## STATE — 2026-12-23

- Correction: only keys with a name of one or two characters are affected. Their line is taken for a new line. Keys abc and server work.
- The same check also discards a CSS rule with the short first line a {, on the command line. The library then writes the rule, so nothing is lost there. The rule about short lines is not special to YAML.
