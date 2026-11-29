---
trdd-id: DNPINT3Q
title: replace and after edits write what the snippet says and multi-edit refuses a repeated target
column: dev
status: tasked
created: 2026-11-29T11:00:51+0100
updated: 2026-11-29T13:47:04+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-11-29T11:00:51+0100
implementation-commits: [310eb3c, e937996, 2eb990e, c14034a, 8fbd185, 2768d7a, 62e7a3f, 81e60ae, e4f9fb3, 4608a4e, 9463ce5, 02c7ca2]
---

# replace and after edits write what the snippet says and multi-edit refuses a repeated target

## ⏵ STATE — READ THIS FIRST ON RESUME (authoritative; supersedes the body) — 2026-11-29

NEXT ACTION: worker round W8 (A: cli.py cmd_diff and fast_diff notes, indent notes, tab mismatch, one multi-unit refusal for every language on the CLI; B: backup.py undo wording, chunked_merge gate logging and tests), then the docs worker, the full suite, push and deploy. Change A below was REPLACED: its battery rule (310eb3c) rerouted body-only snippets into a 0-token deletion and was removed in 62e7a3f; the issue 47 shape is now an AST gate, _multi_unit_replace_snippet in chunked_merge.py, shared by the CLI and the MCP path (4608a4e, 9463ce5). Issues 52 and 53 (found while fixing this card) are fixed in 4608a4e; tests 02c7ca2.

## Why

Issues 45, 46 and 47 (GitHub), plus two defects found on 2026-11-29 while fixing issue 42: the CLI multi-edit writes one entry and then refuses the next when two entries name one file, and the model-path replace guard refuses a single renamed definition as an "additional symbol". Each one either writes something other than the snippet with exit 0 (47), or refuses with a message that names the wrong cause (46, the guard).

## Changes

A. `src/fastedit/inference/chunked_merge.py` `_deterministic_result_unfaithful_reason`, marker-free branch: a snippet whose context anchor binds the target's LAST content line and that has new content after it continues past the target, so it is a whole replacement. Every original content line must then be a context anchor; otherwise return a reason naming the first original line left out. This is the root cause of 47: the anchored merge kept `"""Old."""` because no rule covered a snippet with more than one new line. It serves the CLI and the MCP text-match alike. Prepending (a new decorator or comment before the first line) is not covered on purpose.

B. Same file, `--after` fast path seams (issue 45): the snippet's own leading and trailing blank lines now replace fastedit's one-line separator instead of adding to it. Leading seam, when the line before is not blank: max(snippet leading blanks, 1) blank lines. Trailing seam, when there are lines after: max(snippet trailing blanks, existing blank lines after, 1) in total. The definition-line landing (issue 16) and the end-of-file case are unchanged. A snippet without edge blank lines gives exactly today's output, so the golden corpus and its oracle keep their one-separator contract; PEP 8's two lines come from the snippet's own blank lines.

C. Same file, the `replace=` guard: the snippet's first top-level definition IS the target's replacement, renamed or not, so its name is not an extra (a single renamed definition was refused as "defines additional symbol(s) ['new_name']"). When every remaining extra is a member nested in that head definition, the refusal says so and names the tools that do work: `replace='T.member'`, `fastedit delete <file> T.member`, or a keep-marker. The guard itself (no whole-class merge on the model path) is unchanged.

D. `src/fastedit/cli.py` `_try_deterministic_replace`, Python definition floor: when the snippet does have a definition line but is not exactly one top-level definition, the refusal says how many top-level statements it holds and that one --replace takes one definition, then --after for the rest (issue 46). The message for a snippet with no definition line at all is unchanged.

E. `src/fastedit/cli.py` multi-edit PHASE 1: two entries naming one file, compared by `(st_dev, st_ino)` so a symlink, a hard link or a case variant on a case-insensitive volume counts as the same file, are a PHASE 1 problem. Today the second write is refused by the B37 guard after the first was written, a partial write the command promises never to do. The MCP fast_multi_edit is sequential per entry and needs no change.

F. `CONTRIBUTING.md`: running `scripts/install-dev.sh` inside a checkout installs the user-wide `fastedit` as an editable install of that checkout, so any uncommitted edit there reaches every session on the machine (issue 44); develop against the repo `.venv` and keep the user-wide tool on the managed clone.

## Acceptance

- [ ] A: the 47 reproducer is not written as a merge (exit 1, file unchanged) on the CLI.
- [ ] B: `--after` a top-level Python function with a snippet starting with two blank lines gives two blank lines, not three; a snippet with no edge blank lines gives the same output as before.
- [ ] C: `chunked_merge` replace with a single renamed definition is not refused by the guard; the class-member message names the member tools.
- [ ] D: the 46 reproducer is refused with the new message.
- [ ] E: multi-edit with a file and a symlink to it exits 1 in PHASE 1 and writes nothing.
- [ ] F: CONTRIBUTING has the editable-install note.
- [ ] Single test files pass; CHANGELOG lists each fix.

## Approval log

- 2026-11-29T11:00:51+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
