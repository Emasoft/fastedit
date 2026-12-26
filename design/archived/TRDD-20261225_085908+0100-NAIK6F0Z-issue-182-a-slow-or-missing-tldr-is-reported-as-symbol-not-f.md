---
trdd-id: NAIK6F0Z
title: Issue 182 a slow or missing tldr is reported as Symbol not found
column: complete
status: archived
created: 2026-12-25T08:59:08+0100
updated: 2026-12-26T06:28:15+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T08:59:08+0100
implementation-commits: [3b2d4c7, 2ccda6a, 3ac9bb1, 6c124ec, bd312be]
---

# Issue 182 a slow or missing tldr is reported as Symbol not found

GitHub issue 182, https://github.com/Emasoft/fastedit/issues/182

The symbol search for files without rules turns a timeout, a missing tldr and an unreadable answer into an empty list, so the message says that the symbol does not exist.

## Acceptance checklist
- [x] The example of the issue works or is refused with the right reason.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T08:59:08+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T14:38:00+0100 — column → dev by main-agent@fastedit. Code and tests written in a scratch copy
- 2026-12-26 — Result: merged with pull request 195 (3c06c70). fastedit waits for tldr without a time limit, as the user decided. With a tldr that sleeps 12 seconds the example is written; without tldr the message names the missing program; 23 of the 27 new tests fail on 95b7cec.
- 2026-12-26T06:28:15+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 195 (3c06c70); examples checked on main; full suite clean on bd312be.

## Decisions

- 2026-12-26 — USER (verbatim): "no fallback. if tldr is slow, it should simply wait and retry until it works." Reading: fastedit sets no time limit of its own on tldr, asks again when tldr says it is busy (exit code 75), and never uses another parser because tldr was slow.
