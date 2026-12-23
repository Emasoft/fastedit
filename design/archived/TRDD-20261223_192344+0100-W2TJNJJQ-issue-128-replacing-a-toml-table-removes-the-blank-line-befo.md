---
trdd-id: W2TJNJJQ
title: Issue 128 replacing a TOML table removes the blank line before the next table
column: complete
status: archived
created: 2026-12-23T19:23:44+0100
updated: 2026-12-24T00:15:15+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T19:23:44+0100
implementation-commits: [8bdee43, 0a426d3]
---

# Issue 128 replacing a TOML table removes the blank line before the next table

GitHub issue 128, https://github.com/Emasoft/fastedit/issues/128

The line range of a table takes in the blank line below it, and the whole range is swapped. That is the likely cause, not traced. Other formats whose sections take in the blank lines below them, such as Markdown, must be tried too.

## Acceptance checklist
- [x] The blank line before the next table stays, on the command line and in the library.
- [x] The other formats with sections were tried and the result is noted here.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T19:23:44+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T23:01:24+0100 — column → dev by main-agent@fastedit.
- 2026-12-24T00:15:15+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- Cause traced: the TOML entry in the format table does not turn on trim_trailing_blank_lines, which Markdown uses. Turning it on is the whole change. A wider version that also moved the comment above the next table was tried and rejected, because a snippet that repeats the comment would write it twice. That is issue 135 now; the spacing of move is issue 136, a snippet with two tables issue 137.
- Other formats, one replace each: Markdown, JSON, Python, JavaScript, CSS, Ruby and HTML keep the blank line. YAML went to the merge model, INI has no symbols. The ranges of XML, SQL, CSS and HTML symbols hold no blank line at the end. Dockerfile, GraphQL and COBOL gave no symbols in the probe, so they are untested, and so is the test format.
- Known effect: moving a table leaves one more blank line than today, as in Markdown (issue 136).
- Later probes: Dockerfile (file name with .dockerfile), XML and SQL keep the blank line with one replace each. A YAML key with a longer name keeps it when a line is added. Untested: INI, GraphQL, COBOL and the test format. Deleting a table that has another one below it kept the blank line before the change too.
- Code commit 8bdee43. The first full suite had one failure: the golden manifest held the old range of a table. The generator has the new ranges and gives the same expected texts. A second full suite runs on the commit.

## STATE — 2026-12-24

- Done: merged with pull request 141, reviewed by the bot without findings. Full suite 4,300 passed, 0 failed, on f858f42.
