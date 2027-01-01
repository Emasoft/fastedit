---
trdd-id: QIVESIPU
title: A comment as a link is not seen when a link has the same text (issue 239)
column: testing
status: tasked
created: 2027-01-01T15:13:37+0100
updated: 2027-01-01T15:57:42+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T15:13:37+0100
implementation-commits: [8b27986, a21b6f8]
---

# A comment as a link is not seen when a link has the same text (issue 239)

## Approval log

- 2027-01-01T15:13:37+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01T15:15:56+0100 — column → testing by main-agent@fastedit.

## Goal

Issue https://github.com/Emasoft/fastedit/issues/239. A comment written as a link is seen as one, also when an ordinary link in the file has the same text.

## Checks

- [x] The new tests pass and fail on main (1e8536c)
- [ ] The full suite passes on the commit that is merged
- [ ] The example of the issue is right on main after the merge
