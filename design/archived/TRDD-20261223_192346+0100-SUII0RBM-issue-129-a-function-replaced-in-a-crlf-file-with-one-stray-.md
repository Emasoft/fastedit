---
trdd-id: SUII0RBM
title: Issue 129 a function replaced in a CRLF file with one stray CR gets LF line ends
column: complete
status: archived
created: 2026-12-23T19:23:46+0100
updated: 2026-12-23T23:48:09+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T19:23:46+0100
implementation-commits: [d4fbe4f, a854034, 23ea1b7, ee33f95]
---

# Issue 129 a function replaced in a CRLF file with one stray CR gets LF line ends

GitHub issue 129, https://github.com/Emasoft/fastedit/issues/129

In a file with CRLF line ends and one stray CR the library writes a replaced function with LF line ends. The command line was not tried.

## Acceptance checklist
- [x] The replaced function gets the line ends of the file, on the command line and in the library.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T19:23:46+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T22:31:56+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T23:48:09+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-23

- The defect is wider than the title: in any file that mixes line ends the edited function can come back with LF, unchanged lines included, and a blank line can disappear when a new CR meets a kept LF. Prototype: the edit runs on an LF copy, as for issue 124, and one step gives the line ends back. A kept line keeps its end, a changed line gets the end of the one it replaces, an added line that of the line above. The test test_mixed_file_replace_b_matches_known_good_byte_exact_result records the old defect and must change.
- Code commit d4fbe4f. Full suite 4,287 passed, 0 failed. Four random rounds: text differs 7 to 0 of 104 in the library, an unchanged line with another end 40 to 3. The three are a JavaScript class in which a method changes its place.
- Done: merged with pull request 138. The review bot found that repeated lines could get another end, fixed in 23ea1b7, which the bot did not review. Full suite 4,288 passed, 0 failed.
