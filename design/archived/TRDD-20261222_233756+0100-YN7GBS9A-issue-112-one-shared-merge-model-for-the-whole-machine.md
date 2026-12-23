---
trdd-id: YN7GBS9A
title: Issue 112 one shared merge model for the whole machine
column: complete
status: archived
created: 2026-12-22T23:37:56+0100
updated: 2026-12-23T06:05:22+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: feature
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-22T23:37:56+0100
---

# Issue 112 one shared merge model for the whole machine

GitHub issue 112. User, 2026-12-22, verbatim: "And have you optimized fastedit to avoid loading multiple instances of the llm model? optimize it as much as you can." Plan: the first edit that needs the model starts one background process on a private local socket; the CLI and all MCP servers use it; requests run one at a time with a time limit, so a hung merge cannot stall the others; it unloads and exits after 5 idle minutes; a newer fastedit or another model replaces it. Fallback when it cannot start, and on Windows: load in the own process with a limit of 1, and an MCP server unloads its engine before it gives up its slot, so an idle server never blocks the others. The pool size no longer adds copies. Tests: unrelated edits from two clients must not affect each other; several CLI commands and MCP servers at once load one copy; measure memory and time before and after.

## Approval log

- 2026-12-22T23:37:56+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-23T00:55:02+0100 — column → dev by main-agent@fastedit.
- 2026-12-23T06:05:22+0100 — COMPLETE by main-agent@fastedit. archived as complete (from column dev).

## STATE — 2026-12-22

- Stuck request: the shared process has a watchdog. After FASTEDIT_MODEL_REQUEST_TIMEOUT_S (default 300) it answers that client with an error and exits, because a running generation cannot be stopped from inside. Waiting clients see the connection close, start a new process and send their request again. A client tries this at most twice, then reports the error; the file is unchanged.
- Cost of the fallback: an MCP server without the shared process loads the model again for every edit that needs it, because it unloads before it gives up its slot. This is slower than today and only applies when the shared process cannot run.
- Replaces the retry rule above: the shared process tells a client when its merge starts. If it ends after that, the merge is an error and is never run again anywhere. A merge that was only waiting is sent again, at most 10 times.
- First measurement, real model, one run on a busy Mac, three CLI edits at once and one more: peak 8098 MB with two copies before, 2276 MB with one copy after; 47.6 s and 27.3 s before, 39.5 s and 15.2 s after. The old code ran first, so a warm disk cache may have helped the new one. The shared process keeps its memory for 5 idle minutes. HTTP merges are no longer limited in number.
- 2026-12-23, real model. Three merges give the same text through the shared process and through a model loaded in the own process, in two orders. One edit of a text file was written through it (19 tokens). The PHP edits used for the timings are refused with both.
- Memory: three MCP servers idle after one edit each, 6320 MB with three copies before, 2373 MB with one copy now, 152 MB after an idle time of 25 s. CLI, new code first: peak 8039 MB before, 2444 MB now.
- Time, busy Mac, load 100 to 250: three CLI edits at once 87.3 s before and 57.4 s now, in the first run 47.6 s and 39.5 s. Three MCP edits at once 40 to 76 s before, 63 to 72 s now. One MCP edit 13.4 and 20.3 s before, 9.9 and 48.7 s now. Starting and connecting costs 0.1 to 0.3 s; the rest is importing and loading the model, which varies with the load. The 48.7 s run was not explained.
- Five pairs timed by phase, load about 107: import and load took 9.8 to 18.1 s in the own process (middle 15.6) and 9.9 to 16.1 s in the shared one (middle 13.6), plus 0.1 to 0.4 s to start it. This replaces the sentence above about the cost; earlier only two of four pairs had been read.
- Correction of the phase timings: 13.6 s already includes the start; import and load alone have a middle value of 13.5 s.
- 2026-12-23: a client that runs across an update keeps sharing (the version is read per request); the end of the process through another client's merge is no longer taken for a failed start. The crash and waiting tests passed 20 of 20 runs, four at a time, at load 150.
- 2026-12-23, final code, real model: three merges equal to a model in the own process; one CLI edit and one MCP edit were written by the same process with one load (9.7 s) and merges of 1.8 and 1.3 s. All 30 shared-model tests passed in 12 runs, four at a time, at load 150. A program with older messages than the shared process gets an error that asks for a restart. An earlier version of the test for a hanging load failed in 2 of 20 runs, because a start took longer than the limit of the test.
- 2026-12-23: a Python edit by the CLI and a text edit by an MCP server, sent at the same moment, were both written by one process with one load (9.1 s), merges of 1.4 and 1.7 s. Five earlier test runs took 40 to 60 s longer than the others, four of them at the same moment; 60 later runs did not show it and the cause was not found. A start of over 5 s is now announced.
- 2026-12-23, commit b7e5c5c: full suite 3927 passed, 0 failed, 41 skipped, 64 deselected. A test for the time limit of the waiting message was added after it; its file passed 37 of 37. Three idle MCP servers, one edit each: 2270 MB, one copy, 147 MB after 25 s idle. Eight edits waiting for a model that never loads cost 3 loads in each of three runs; the commit message of b7e5c5c says about four, which was an estimate. The waiting message goes to stderr only, so an MCP client does not see it. Installing on this Mac waits for the user.
- 2026-12-23, review of pull request 114, three findings, all confirmed and fixed. Without the shared process, an MCP server could load a model per waiting edit (6 in the test), because a pool thread shared the slot of its last edit. The identity did not cover the prompts. On Linux an edit could wait in connect() without a limit when the queue is full; on macOS it gave up after 60 s. Also fixed: a cancelled MCP call gave its slot back while its model was still loading. Correction: the commit message of 6106a01 says that no test failed without the bound of the waiting message. That is wrong, an older test fails without it, 4 of 4 runs.
- 2026-12-23: the identity also missed split_join.py, which ast_analyzer.py imports inside functions. The test now reads the imports from the source, late ones included, and compares them with the list in both directions. The three PHP edits of the memory test are refused and not written; they do load the model. Repeated at 171f30e: 2363 MB with one copy, 149 MB after 25 s idle, 17.6 to 21.5 s for three MCP edits at once; at b7e5c5c 35.3 to 55.4 s.
- 2026-12-23: rereading 171f30e showed that an engine whose load failed kept its slot and then waited for that same slot at the next merge. Fixed with a test. Ten counter-checks, each fails a test within about a minute; none hangs any more.
- 2026-12-23: Greptile did not run on the three commits after its review, so a Sonnet subagent with a fresh context reviewed them (report reports_dev/sonnet-worker/20261223_051607+0100-review-6106a01-2bdfa6f.md). Four defects, all of the fallback without the shared process or of rare cases, fixed with tests: a cancelled MCP call could lose the queued unload and keep the model for the life of the server; a shared process whose socket cannot be reached was waited for 15 minutes instead of 60 s; the thread of a cancelled call went on with its next chunks, and could use the model while it was unloaded. The reviewer's scripts now show the right result.
- 2026-12-23: merged as pull request 114 at 58a1ff0. Full suite there 3940 passed, 0 failed, 41 skipped, 64 deselected. A second subagent review of the last commit found no regression; four rare leftovers are GitHub issue 117. Greptile reviewed only 6106a01. Not installed on this Mac: waits for the user.

## Acceptance checklist

- [x] several CLI commands and MCP servers at once load one copy of the model, measured with the real model
- [x] a stuck or crashing merge does not stop the others and never ends an MCP server; full suite passes
