---
trdd-id: WAIK9R2H
title: Answer the open findings of the review bot on merged pull requests
column: dev
status: tasked
created: 2026-12-23T21:06:02+0100
updated: 2026-12-23T21:46:21+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T21:06:02+0100
---

# Answer the open findings of the review bot on merged pull requests

User, 2026-12-23: "check the issues open on the github repo by the bots". No open issue is by a bot. On merged pull requests 17 review threads of greptile-apps were open without a reply, and 3 were resolved without one. All 20 were checked against the code of 2026-12-23.

- Fixed before: pull requests 66 (2), 71, 73, 74, 76 for the single route, 82 (4), 93, 97 (2), and the resolved ones of 94 and 99 (2). Only the reply was missing.
- Real: 96, the rule for .trashcan/ hides the two files it should let through; 80 and the batch half of 76, no test sends a model answer through the real batch route.
- 75 and 79 correct a line in an archived card. Archived cards are frozen, so the correction stays in the thread.
- Found on the way: the test that chunked_merge is guarded only looked for __wrapped__, which the LF copy of issue 124 also sets.

## Acceptance checklist
- [ ] The two real findings are fixed, with a test that fails when the merge loses its guards.
- [ ] Each of the 20 threads has a reply and is resolved.
- [ ] The full suite is green and the change is merged by its own pull request.

## Approval log

- 2026-12-23T21:06:02+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T21:06:04+0100 — column → dev by main-agent@fastedit.

## STATE — 2026-12-23

- Correction: the text above and commit 4c59125 say that no test sent a model answer through the real batch route. That is wrong. Two tests of issue 112 in tests/test_issue112_shared_model.py do, for the shared model. None did it for the guards of issue 63. The full suite on 5369d45 had one failure, the 60-second limit of job rollback (issue 110); that part passed when run again, 10 passed.
