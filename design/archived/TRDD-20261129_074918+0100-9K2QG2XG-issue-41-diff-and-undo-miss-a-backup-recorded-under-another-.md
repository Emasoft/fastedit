---
trdd-id: 9K2QG2XG
title: issue 41 diff and undo miss a backup recorded under another spelling of the path
column: complete
status: archived
created: 2026-11-29T07:49:18+0100
updated: 2026-12-02T13:57:52+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-11-29T07:49:18+0100
implementation-commits: [7261327, 4b3ce19, 05e3bf6, 3d2b31c, f056c5a, b80501d]
---

# issue 41 diff and undo miss a backup recorded under another spelling of the path

GitHub issue: https://github.com/Emasoft/fastedit/issues/41

## Problem
`fastedit diff a.md` run from the folder of a file just edited as `fastedit edit /abs/a.md` prints "No backup recorded for a.md". `BackupStore._hash` (src/fastedit/mcp/backup.py) hashes the path string as typed, so the absolute and the relative spelling of one file are two backup histories. The same flaw lets two different files typed as the same relative name share one history, and a path through a symlinked folder miss the history of its target.

## Fix
Key every backup by `os.path.realpath(file_path)`, in `_hash`, the one function every store, lookup, peek, pop, meta and prune path goes through.

## Acceptance
- [x] a backup stored under the absolute path is found by the relative path from its folder
- [x] two files typed as the same relative name in two folders keep separate histories
- [x] a path through a symlinked folder and its real path share one history
- [x] `fastedit edit <abs> --lines` then `fastedit diff <relative>` shows the diff (the issue 41 reproducer)
Verified: all 14 #41/#42 regression tests passed in the 0.7.0 candidate run at ab4ea68; the relevant source and tests are unchanged since that run. This does not mark the release gate passed.

## Approval log

- 2026-11-29T07:49:18+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-11-29T07:53:31+0100 — column → dev by main-agent@fastedit. fix 7261327 and tests in progress
- 2026-12-02T13:57:05+0100 — column → testing. Recorded regression-test evidence and verified acceptance criteria.
- 2026-12-02T13:57:06+0100 — column → ai_review. Acceptance checklist verified against implementation and regression evidence.
- 2026-12-02T13:57:52+0100 — COMPLETE by main-agent@fastedit. All four acceptance criteria are verified and the regression-test evidence is recorded; completing the local implementation without claiming release gate passage..
