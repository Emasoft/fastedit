---
trdd-id: YENRK7O0
title: issue 42 writes through a symlink replace the link with a regular file
column: complete
status: archived
created: 2026-11-29T08:01:20+0100
updated: 2026-12-02T13:57:53+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-11-29T08:01:20+0100
implementation-commits: [b80501d, 746ca3a, 1665f06, 2db9755, 6ad7bc1, 49bc76b, e2942e8, 1443c85]
---

# issue 42 writes through a symlink replace the link with a regular file

GitHub issue: https://github.com/Emasoft/fastedit/issues/42

## Problem
`_atomic_write` (src/fastedit/mcp/backup.py) and `stream_commit.commit_insertion` write a temp file and `os.replace` it over the path they were given. When that path is a symlink, the rename replaces the link with a regular file and the target is never edited, so `fastedit edit link.md`, `append` and `--replace-literal` silently fork the file. Batch jobs are not affected: `batch_manifest.iter_files` skips links and the executor checks `lstat`.

## Fix
Resolve the destination with `os.path.realpath` before the backup, the temp, the mode, the stat guard and the rename, in both writers, so the edit lands in the target and the link stays. Key backups by the full realpath again (the key `file_lock.lock_file_for` uses), because a link and its target are now one file with one history.

## Acceptance
- [x] an edit, an append and a literal replace through a symlinked file keep the link and change the target
- [x] the large-file stream commit through a symlink keeps the link and changes the target
- [x] diff and undo through the link and through the target find one shared history
- [x] the issue 41 tests still pass
Verified: all 14 #41/#42 regression tests passed in the 0.7.0 candidate run at ab4ea68; the relevant source and tests are unchanged since that run. This does not mark the release gate passed.

## Approval log

- 2026-11-29T08:01:20+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-11-29T08:03:12+0100 — column → dev by main-agent@fastedit. fixes b80501d and 746ca3a and tests committed
- 2026-12-02T13:57:52+0100 — column → testing by main-agent@fastedit. Recorded regression-test evidence and verified acceptance criteria.
- 2026-12-02T13:57:53+0100 — column → ai_review by main-agent@fastedit. Acceptance checklist verified against implementation and regression evidence.
- 2026-12-02T13:57:53+0100 — COMPLETE by main-agent@fastedit. All four acceptance criteria are verified and the regression-test evidence is recorded; completing the local implementation without claiming release gate passage..
