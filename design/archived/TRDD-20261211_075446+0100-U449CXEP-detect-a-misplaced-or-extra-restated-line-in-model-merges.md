---
trdd-id: U449CXEP
title: Detect a misplaced or extra restated line in model merges
column: complete
status: archived
created: 2026-12-11T07:54:46+0100
updated: 2026-12-13T02:26:25+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-11T07:54:46+0100
implementation-commits: [6a9e2a4, 6789b87, 53b5c78]
---

# Detect a misplaced or extra restated line in model merges

GitHub issue 63. Uncovered by the 0.7.0 fan-out guard. Also check whether a failed chunk validation should refuse the whole batch.

## Approval log

- 2026-12-11T07:54:46+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-11T22:25:53+0100 — column → dev by main-agent@fastedit.
- 2026-12-13T02:26:25+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## Acceptance checklist

- [x] A batch with failed chunks is refused and names the failed edits (CLI batch-edit, multi-edit, MCP batch tools)
- [x] MCP multi-edit refuses only the failed file and still reports files already written
- [x] DECISION 2026-12-13: a single misplaced line or one extra copy of a restated line is NOT detected. A snippet may legitimately repeat a line, so no count rule can separate an extra copy from an intended one without refusing valid edits. Documented on issue 63; the reliable check is fastedit diff after an edit.
- [x] Shipped in 0.7.1 to 0.7.3 after the full test suite (batch refusals, fan-out guard)
