---
trdd-id: V8J2YYEU
title: Installer runs pull and doctor with the installed tool (GitHub issue 85)
column: complete
status: archived
created: 2026-12-18T09:54:35+0100
updated: 2026-12-18T09:54:57+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: user
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-18T09:54:35+0100
---

# Installer runs pull and doctor with the installed tool (GitHub issue 85)

Issue https://github.com/Emasoft/fastedit/issues/85, fixed by PR 86 (commit 3008134, merge bd2d6f0). Full suite 3418 passed; the new test fails against the old installer. Card written after the merge. Known limits: installed_fastedit falls back to the bare PATH name without a warning, and that branch has no test. No real installer run has exercised the fix yet.

## Acceptance

- [x] pull and doctor run the binary in uv tool dir --bin
- [x] merged to main and issue closed

## Approval log

- 2026-12-18T09:54:35+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-18T09:54:57+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).
