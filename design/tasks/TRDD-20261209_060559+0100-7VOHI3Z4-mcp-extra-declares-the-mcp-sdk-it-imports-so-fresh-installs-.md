---
trdd-id: 7VOHI3Z4
title: MCP extra declares the mcp SDK it imports so fresh installs do not get mcp 2
column: dev
status: tasked
created: 2026-12-09T06:05:59+0100
updated: 2026-12-10T11:09:47+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-09T06:05:59+0100
---

# MCP extra declares the mcp SDK it imports so fresh installs do not get mcp 2

## Problem
`src/fastedit/mcp/server.py:31` imports `from mcp.server.fastmcp import FastMCP` (the official mcp SDK), but the `mcp` extra in pyproject.toml declares `fastmcp>=0.4.0`, which fastedit never imports. uv tool install ignores uv.lock, so a fresh install (verified 2026-12-09 in a Linux ARM64 container, reports_dev/release/issue62-matrix/20261209_055912-mcp-linux.log) resolves fastmcp 4.2.7, which pulls mcp 2.x, and the server dies on import: 'No module named mcp.server.fastmcp ... This is mcp 2.x'. The lock hides it (fastmcp 3.2.4 pins mcp<2; locked mcp 1.27.0). `fastedit doctor` checks `import fastmcp`, so it reports OK on a dead server.

## Acceptance
1. The mcp extra declares `mcp>=1.24.0,<2` instead of fastmcp; uv.lock regenerated in an isolated scratch copy; no unrelated version moves.
2. doctor checks `mcp.server.fastmcp` importability.
3. Docs and comments that call the extra fastmcp are corrected (CONTRIBUTING.md:11, scripts/install-dev.sh:782, CHANGELOG 0.7.0 entry).
4. A fresh Linux ARM64 container install starts `fastedit-mcp` over stdio and lists the tools.

## Approval log

- 2026-12-09T06:05:59+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-10T11:09:47+0100 — column → dev by main-agent@fastedit.
