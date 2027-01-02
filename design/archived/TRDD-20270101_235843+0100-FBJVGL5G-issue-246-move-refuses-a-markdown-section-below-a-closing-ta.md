---
trdd-id: FBJVGL5G
title: Issue 246 move refuses a Markdown section below a closing tag
column: complete
status: archived
created: 2027-01-01T23:58:43+0100
updated: 2027-01-02T01:49:59+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T23:58:43+0100
implementation-commits: [c28a721]
---

# Issue 246 move refuses a Markdown section below a closing tag

## Approval log

- 2027-01-01T23:58:43+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-02T01:49:59+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column testing).

## Goal

Issue https://github.com/Emasoft/fastedit/issues/246. A section can move below a closing tag also when no blank line stood below it.

## Result

c28a721: behind a closing tag or an end comment one blank line is put when the copied gap has none. Found by an agent that checked issue 215, as a missing blank line, and then with a div, where the move was refused.
Merged with pull request 258 as f6d61d9; main has the same files as 0f63827, which passed the full suite (7,192 tests).

## Checks

- [x] The new tests pass, and 4 of their 8 cases fail on 4b82e7d
- [x] The full suite passes on the commit that is merged
- [x] The commit is on main
