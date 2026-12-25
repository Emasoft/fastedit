---
trdd-id: O2NR1FWF
title: Issue 137 replacing a TOML table with a snippet of two tables writes the second one twice
column: complete
status: archived
created: 2026-12-23T23:01:22+0100
updated: 2026-12-25T08:28:40+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T23:01:22+0100
implementation-commits: [ee7fbc0, f93e453]
---

# Issue 137 replacing a TOML table with a snippet of two tables writes the second one twice

GitHub issue 137, https://github.com/Emasoft/fastedit/issues/137

Command line only. The result is invalid TOML with exit code 0.

## Acceptance checklist
- [x] The examples of the issue give the expected result, on the command line and in the library where it applies.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T23:01:22+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 181 (c2feedc). The example is refused with the name of the second table, on main. Full suite on f93e453: 4,909 passed, 0 failed, 43 skipped, 64 deselected.
- 2026-12-25T08:28:40+0100 — COMPLETE by main-agent@fastedit. Merged in pull request 181, suite green, issue closed.
