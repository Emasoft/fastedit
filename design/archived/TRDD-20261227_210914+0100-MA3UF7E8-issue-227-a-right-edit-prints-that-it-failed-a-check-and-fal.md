---
trdd-id: MA3UF7E8
title: Issue 227 a right edit prints that it failed a check and falls through to the model
column: complete
status: archived
created: 2026-12-27T21:09:14+0100
updated: 2027-01-01T13:20:36+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T21:09:14+0100
implementation-commits: [425706f]
---

# Issue 227 a right edit prints that it failed a check and falls through to the model

GitHub issue Emasoft/fastedit#227.

A right edit prints that the text match failed a check and falls through to the model, although no model is asked.

## Acceptance

- [x] An edit that succeeds without the model prints no message about an inner step.
- [x] When the model is asked or the edit is refused, the reason is still printed.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T21:09:14+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2027-01-01 — Merged to main with pull request 234 (80f2e43); the examples were run on that commit. Full suite on ddb983a, the same files: 6,590 passed, 0 failed. Closed by main-agent@fastedit.
- 2027-01-01T13:20:36+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column todo).

## Findings

- 2027-01-01 — 425706f: what an inner step says waits. It is told before the model is asked and before an error, and not after a right edit. Covers edit, batch-edit and multi-edit, six messages in all. The draft first lost the reason of a batch that is refused at its end; that is a test now.
- 2027-01-01 — A snippet that leaves out one old line is still named by the note after the edit, tried in Python, Kotlin and Go. A line that stands in the place of another one has no note, as before; only the alarming message named it. MCP: after a right edit the message has the level INFO in the log.
- 2027-01-01 — Exceptions to "before any error": when another program changes the file before the write, and when the encoding of the file lacks a character of the new text in multi-edit, the error stands alone. A step that failed before is no reason for these two. The plan had also said that library use does not change: a caller of chunked_merge without a log set up does not see the message after a right edit any more.
