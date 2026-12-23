---
trdd-id: 1B9YJLAI
title: Issue 107 Python whole-function replace keeps old lines when the last line changes
column: complete
status: archived
created: 2026-12-22T22:54:49+0100
updated: 2026-12-23T16:35:12+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T22:54:49+0100
implementation-commits: [ee426c7, bb06c1a]
---

# Issue 107 Python whole-function replace keeps old lines when the last line changes

GitHub issue 107. A Python function has no closing line, so a snippet whose last line is new looks the same as one that only adds lines. Done when the function equals the snippet, or the edit is refused, or the message names the kept lines, with tests.

## Approval log

- 2026-12-22T22:54:49+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T11:49:26+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T16:35:12+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- Rule chosen: the edit is written as today, and the success message says how many original lines the snippet does not list were kept, the first of them, and how to replace the whole function (undo, then a line edit, with --indent for an indented method). Not refused, because a snippet that only adds lines looks the same. The kept lines come from the written text, not from the match, which drops some unlisted lines itself. Prototype outside the repository, on 84212b7: 2280 random rewrites in Python, JavaScript and Ruby, with assignments, changed signatures, methods and snippets without the closing line; each mixed result had the right count and first line. JavaScript and Ruby mix only when the closing line is missing. A Python snippet with the signature and one new line is swapped whole, with a note, as before.
- When the old lines stay, exactly: the snippet shares two or more lines with the function, does not end on its last line, and the content check accepts the match. With fewer shared lines, or when the check rejects the match, as for a changed definition line, the function is replaced whole with a note. When it ends on the last line, issue 105 decides.
- Merged on main with pull request 126, commits ee426c7 and bb06c1a; the second one corrects the first kept line when lines repeat, found by the review. Full suite 4128 passed, 0 failed.

## Acceptance checklist

- [x] the function equals the snippet, or the edit is refused, or the message names the kept lines, with tests; full suite passes
