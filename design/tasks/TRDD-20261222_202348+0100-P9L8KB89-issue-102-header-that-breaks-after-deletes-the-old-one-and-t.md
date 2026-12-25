---
trdd-id: P9L8KB89
title: Issue 102 header that breaks after = deletes the old one and three false refusals
column: dev
status: tasked
created: 2026-12-22T20:23:48+0100
updated: 2026-12-25T13:29:00+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T20:23:48+0100
---

# Issue 102 header that breaks after = deletes the old one and three false refusals

## Plan

GitHub issue 102, left over from issue 101 (PR 104). A header whose value starts on the next line still deletes the old header. A postfix ? or ! before the brace, a value with an unpaired quote, and && after if let are refused although nothing would be lost.

## Acceptance checklist

- [ ] the wrapped header is refused, and the merge validator rejects a merge that drops a line when the new statement breaks right after =; each false refusal replaces again or is documented as a limit; tests for each; the random comparison of old and new code moves from the local scripts into the repository and includes wrapped and brace-language headers; full suite passes

## Approval log

- 2026-12-22T20:23:48+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25T13:29:00+0100 — column → dev by main-agent@fastedit. Code written, tests running
