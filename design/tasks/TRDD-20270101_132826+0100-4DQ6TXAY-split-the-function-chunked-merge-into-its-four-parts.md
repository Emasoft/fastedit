---
trdd-id: 4DQ6TXAY
title: Split the function chunked_merge into its four parts
column: backburner
status: tasked
created: 2027-01-01T13:28:26+0100
updated: 2027-01-01T13:28:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: refactor
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2027-01-01T13:28:26+0100
---

# Split the function chunked_merge into its four parts

The function has 1,622 lines. The bug scanner does not finish on its file with the normal limits: exit code 2. It finishes when the limit per function is raised, and not when only the limit for the whole file is. Which function exceeds it was not read from the output. After the release of 0.9.0, because users see no change.

## Plan

- Four functions in the same file, one commit each: insert below a symbol (226 lines), replace (677), merge of a whole file (158), merge chunk by chunk (189). Each returns what the next part needs, among it `snippet` and `new_body`, which replace changes.
- First a prototype in a scratch tree.

## Acceptance

- [ ] The scanner finishes on the prototype with its normal limits. If not, nothing is committed.
- [ ] The full suite is clean and no test is changed.
- [ ] Old and new code give the same result, note and error for random edits: at least 300 for each part, with markers, classes, CRLF, broken files and a stand-in model that answers wrongly or is cut off. Branch coverage shows that each moved block ran.
- [ ] For each kind of edit the median of at least 15 runs is not more than 5 percent slower.

## Approval log

- 2027-01-01T13:28:26+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
