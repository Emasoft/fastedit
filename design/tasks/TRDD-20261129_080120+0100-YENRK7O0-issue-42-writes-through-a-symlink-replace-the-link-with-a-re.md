---
trdd-id: YENRK7O0
title: issue 42 writes through a symlink replace the link with a regular file
column: dev
status: tasked
created: 2026-11-29T08:01:20+0100
updated: 2026-11-29T08:03:12+0100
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
---

# issue 42 writes through a symlink replace the link with a regular file

GitHub issue: https://github.com/Emasoft/fastedit/issues/42

## Problem
`_atomic_write` (src/fastedit/mcp/backup.py) and `stream_commit.commit_insertion` write a temp file and `os.replace` it over the path they were given. When that path is a symlink, the rename replaces the link with a regular file and the target is never edited, so `fastedit edit link.md`, `append` and `--replace-literal` silently fork the file. Batch jobs are not affected: `batch_manifest.iter_files` skips links and the executor checks `lstat`.

## Fix
Resolve the destination with `os.path.realpath` before the backup, the temp, the mode, the stat guard and the rename, in both writers, so the edit lands in the target and the link stays. Key backups by the full realpath again (the key `file_lock.lock_file_for` uses), because a link and its target are now one file with one history.

## Acceptance
- [ ] an edit, an append and a literal replace through a symlinked file keep the link and change the target
- [ ] the large-file stream commit through a symlink keeps the link and changes the target
- [ ] diff and undo through the link and through the target find one shared history
- [ ] the issue 41 tests still pass

## Approval log

- 2026-11-29T08:01:20+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-11-29T08:03:12+0100 — column → dev by main-agent@fastedit. fixes b80501d and 746ca3a and tests committed
