---
trdd-id: 503OO59V
title: Measure the speed of the merge model without the kept cache copies
column: todo
status: tasked
created: 2027-01-01T13:28:25+0100
updated: 2027-01-01T13:28:25+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: audit
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T13:28:25+0100
---

# Measure the speed of the merge model without the kept cache copies

Follow-up of TRDD-68UVIJJ7 (GitHub issue 221). That card says "it is not slower". The measurement behind it was made on a busy machine: 36 of 56 pairs were faster, and 2 of 6 medians were 5 percent slower. So that was not shown.

## Acceptance

- [ ] On a quiet machine (load below the number of cores) the code before and after the change answers the same prompts, in turns, at least 15 times each. The prompts have at least three lengths.
- [ ] Passes when no median is more than 5 percent slower. Otherwise an issue is opened.
- [ ] The result stands in this card before the release of 0.9.0.

## Approval log

- 2027-01-01T13:28:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
