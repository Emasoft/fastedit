---
trdd-id: B037HPB6
title: Issue 136 move can write a method into another function and leaves wrong blank lines
column: complete
status: archived
created: 2026-12-23T23:01:18+0100
updated: 2026-12-24T02:30:18+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T23:01:18+0100
implementation-commits: [b859b2e, b798edc, e462b04, 46aea6d, 3d93c8d, 155e15e, e06494c, 3d1dc33]
---

# Issue 136 move can write a method into another function and leaves wrong blank lines

GitHub issue 136, https://github.com/Emasoft/fastedit/issues/136

Seen in Python, JavaScript, Markdown and TOML. The code stays valid.

## Acceptance checklist
- [x] The examples of the issue give the expected result, on the command line and in the library where it applies.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T23:01:18+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T00:15:17+0100 — column → dev by main-agent@fastedit.
- 2026-12-24T02:30:18+0100 — COMPLETE by main-agent@fastedit. merged with pull request 148, issue 136 closed.

## STATE — 2026-12-24

- The line above that the code stays valid is wrong. Moving a method after its own class writes it into the next function, exit code 0, because the target position is not corrected when the target holds the symbol. Moving between levels of indentation changes the meaning too, because move does not indent.
- Prototype done and tested in scratch: the symbol moves without blank lines, the gap copies the one of the new neighbours, a target inside the symbol is refused, and so is a move where both the parent and the indentation differ. 192 generated moves: wrong text 192 before, 0 after. Two old tests expect a blank line at the end of the file and must change.
- Final rule: the result is parsed, the moved symbol must stand beside its target and every other symbol must keep its parent. This replaces the rules about indentation above, which let harmful moves through three times in review. Code commits b859b2e, b798edc, e462b04 and the one after them.
- Final rule, replaces the entry above: the indentation of symbol and target must be equal, and the structure of the parsed result must fit. Neither is enough alone. Indentation says nothing in Markdown, and the structure check does not see statements that are no symbols. Unevenly indented members of a class are refused.
- Pushed, pull request open. Full suite 4,332 passed, 0 failed, on 60f50cb.
- After the bot's review of pull request 148: symbols are followed by their line, not by their name, because a repeated name has a number that depends on the order. Below the last member of a block the gap is the widest one between the target and the symbol before it, else the gap of the old place. Commits 155e15e and the one after it.
- 3d1dc33: e06494c (never pushed) left the import block out of the comparison, so the block itself could be moved below code that needs it, with exit code 0. It is now left out only when another symbol moves.
- 3d1dc33: for a target that is last in its block, the gap is the wider run of blank lines at the two ends of the lines between the neighbours. Runs further inside do not count, they can be part of a string or of a block. This replaces the widest run of e06494c.
- Merged with pull request 148 as aa70b98, issue closed. Full suite 4,343 passed, 0 failed, on 01fb176. Every example of the issue was run again on the merged command line: right place and spacing, or refused with the file unchanged. The bot reviewed 1d90197 only, not the later fixes.
