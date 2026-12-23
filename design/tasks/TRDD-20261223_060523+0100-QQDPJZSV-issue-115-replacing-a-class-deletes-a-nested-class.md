---
trdd-id: QQDPJZSV
title: Issue 115 replacing a class deletes a nested class
column: dev
status: tasked
created: 2026-12-23T06:05:23+0100
updated: 2026-12-23T06:05:23+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T06:05:23+0100
---

# Issue 115 replacing a class deletes a nested class

GitHub issue 115. The guard of issue 106 compares only the direct methods of a class. A snippet that leaves out a nested class, or a method inside one it keeps, deletes it with exit 0; the MCP tools do so when the snippet has no method. Plan: compare nested types as well, and look inside those that stay; count members per name, so that a lost overload or a second type of the same name is seen; name each lost member with its path. Not covered: a nested enum in C#, which fastedit does not list; a lost member with an unrelated new one of the same kind, which reads as a rename; fields. Comes before issue 111.

## Approval log

- 2026-12-23T06:05:23+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
