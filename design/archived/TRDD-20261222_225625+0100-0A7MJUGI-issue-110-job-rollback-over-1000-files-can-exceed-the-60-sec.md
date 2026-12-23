---
trdd-id: 0A7MJUGI
title: Issue 110 job rollback over 1000 files can exceed the 60 second test limit
column: complete
status: archived
created: 2026-12-22T22:56:25+0100
updated: 2026-12-23T22:31:54+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T22:56:25+0100
implementation-commits: [dcff941]
---

# Issue 110 job rollback over 1000 files can exceed the 60 second test limit

GitHub issue 110. Measure rollback against apply for the same 1000 files. If rollback is slower without reason, fix it; if not, change the limit in the test. Done when the cause is measured and the test passes on a busy machine.

## Approval log

- 2026-12-22T22:56:25+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T21:52:57+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T22:31:54+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- Cause: every write asked for the stat of each file in its folder while it looked for leftover temp files, one million calls for a rollback of 1,000 files. Apply does not use that write function. Fixed by checking the name first. CPU time of the rollback 6.6 s before, 2.6 to 3.0 s after, at a load of about 180 to 235.
- Limit of the claim above: the timeout of 60 seconds was not reproduced alone. Rollback took 10 to 16 s before the fix and 5 to 12 s after. The fix removes a measured slowdown. Code commit dcff941. Full suite 4,255 passed, 0 failed, part 49 included. Three more runs of part 49 follow before the issue is closed.
- Done: merged with pull request 134. Part 49 passed four times after the fix, once in the full suite and three times alone, at a load of about 185 to 220. Issue 110 is closed, to be opened again if the limit is passed again.

## Acceptance checklist

- [x] the cause is measured and fixed, a test fails on the old code, the full suite passes with the 60-second limit unchanged, merged by pull request
