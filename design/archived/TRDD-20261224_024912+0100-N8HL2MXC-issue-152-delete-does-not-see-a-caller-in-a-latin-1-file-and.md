---
trdd-id: N8HL2MXC
title: Issue 152 delete does not see a caller in a Latin-1 file and deletes the function
column: complete
status: archived
created: 2026-12-24T02:49:12+0100
updated: 2026-12-24T14:34:01+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T02:49:12+0100
implementation-commits: [cd358d2, 9b939aa, c095b46]
---

# Issue 152 delete does not see a caller in a Latin-1 file and deletes the function

GitHub issue 152, https://github.com/Emasoft/fastedit/issues/152

## Acceptance checklist
- [x] The examples of the issue give the expected result, on the command line and through the MCP tool.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and one pull request closes the issues 152 and 158.
- [x] move-to-file uses the same search and misses imports in such files, so the same remedy covers it.

## Approval log

- 2026-12-24T02:49:12+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T03:16:52+0100 — plan recorded in the STATE block by main-agent@fastedit; no approval needed.
- 2026-12-24T11:40:56+0100 — column → dev by main-agent@fastedit. pull request 157 is merged
- 2026-12-24T14:34:01+0100 — COMPLETE by main-agent@fastedit. merged with pull request 160.

## STATE — 2026-12-24

- Plan: one helper finds the uses of a symbol in code files that are not UTF-8 and hold its name. tldr gets a temporary UTF-8 copy of each such file with --scope file, as _run_tldr_references already does for bare CR, and the hits get the real path back. Tried by hand in Python, JavaScript, Ruby, Java and C: the real uses are found, comments and strings are left out, about 0.1 s per file. delete, move-to-file and rename-all (issue 150) use it.
- Prototype ready in scratch, 19 cases. The folders are those that tldr skips, copied from a measurement and compared with tldr in a test. An unreadable file or a failing tldr makes delete refuse. UTF-16 and binary files stay a limit.
- Third prototype (scratch i152/n3), 22 cases. The rules of tldr depend on more than folder names (walker.rs, a project that is mostly JavaScript keeps build and dist), so they are not copied: only what tldr skips in every project is skipped. Searching more is safe, searching less deletes a function that is still used. Submodules and nested repositories are searched too.
- Final design, commits cd358d2 and the one after it: the files that hold the name are searched as UTF-8 copies in one temporary folder, in groups of at most 5,000 places. Links are not followed. A path that cannot be read makes delete refuse, a locked submodule too. A root that a repository around it ignores is walked without git.
- The groups of files are gone again: the limit of the search is now 1,000,000 uses (issue 158, commit 1ab8c25). Full suite for both issues 0 failed on d47f9c3.
- Merged with pull request 160 as ab9f1d5, issue closed. Full suite 4,478 passed, 0 failed, on 34fa9cb. The bot found that .scala files were left out; 18 other types were missing too. It did not look at the fixes. The examples were run again on main.
