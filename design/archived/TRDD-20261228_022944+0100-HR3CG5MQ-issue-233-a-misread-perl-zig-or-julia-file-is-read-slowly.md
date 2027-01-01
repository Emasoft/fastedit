---
trdd-id: HR3CG5MQ
title: Issue 233 a misread Perl, Zig or Julia file is read slowly
column: complete
status: archived
created: 2026-12-28T02:29:44+0100
updated: 2027-01-01T12:44:30+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-28T02:29:44+0100
implementation-commits: [923801a]
---

# Issue 233 a misread Perl, Zig or Julia file is read slowly

GitHub issue Emasoft/fastedit#233. Found by the review of pull request 231.

## Acceptance

- [x] The text is split into lines once for each symbol map.
- [x] The full suite is green and the issue is closed by a pull request.

## Findings

- 2026-12-28 — 923801a: 4,000 Julia functions took 13.1 seconds before and 0.7 to 1.4 after, on a busy machine. 8,000 take 1.2 seconds, so the time grows with the size of the file and not with its square.
- 2026-12-28 — main does not have this fault: the check for misread code came with issue 198.

## Approval log

- 2026-12-28T02:29:44+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 231 (efde349); the examples were run on that commit. Full suite on 1a744e6, the same files: 6,515 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T12:44:30+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).
