---
# ONE SKILL, TWO LOCATIONS (why this copy exists): skills/fastedit/SKILL.md
# is the single source of truth (the directory `npx skills add` reads);
# src/fastedit/skill/SKILL.md is package data shipped in the wheel and
# staged by `fastedit init`. A build-time force-include cannot replace the
# copy: editable installs (uv sync / uv run) anchor importlib.resources at
# src/, so tests/conftest.py re-copies skills/ -> src/ at every test
# session instead. EDIT THE skills/ COPY ONLY.
name: fastedit
description: >-
  AST-verified code editing via the `fastedit` CLI: edit, insert, replace, rename, move or delete a symbol in a
  source file WITHOUT repeating the old code — tree-sitter locates the target by name (175 languages classified,
  173 e2e-proven offline; 26 wired by extension by default), so the agent writes only the change plus a line or
  two of context (~45% fewer output tokens than diff/SEARCH-REPLACE tools). Insert and anchor-splice paths are 0
  tokens and instant; a 1.7B merge model handles structural rewrites in a ~35-line chunk. Results are validated
  byte-exact (relative tree-sitter parse + content-trait battery) with retry-until-valid; per-file cross-process
  locks and undo backups protect every write. Reach for it when editing code with an LLM without repeating old
  code. Use when the user asks to edit, insert, replace, rename, move or delete a symbol in a source file; when
  asked to fix or modify functions in place; when byte-level safety, concurrent-instance protection and undo
  matter.
license: MIT
---
# fastedit — write only the change
`fastedit` is AST-aware code editing: tree-sitter finds the target symbol by
name, so there is no old code to repeat back. The CLI is the primary surface.
## Core
- **You write ONLY the change** — `--after SYMBOL` / `--replace SYMBOL` target
  the function, class or method by name; `--replace` auto-preserves the signature.
- **Preserve by default (GIGO)** — input defects are preserved byte-exact unless
  targeted. FastEdit validates and edits; it never corrects your source. An edit
  that introduces new parse errors is refused.
- **Fail loud** — every refusal (unknown symbol, unmatched marker, lock conflict,
  parse regression) is a clear non-zero exit; the file is left unchanged.
## Quickstart
```bash
curl -fsSL https://raw.githubusercontent.com/Emasoft/fastedit/main/scripts/install-fork.sh | bash
fastedit doctor
```
The installer is the fork's only install path (not on PyPI: `fastedits` there
is upstream's). It installs the platform extras, the grammar pack, the merge
model (1.8 GB `mlx-8bit` on Apple Silicon, `bf16` on Linux/GPU) and this skill;
`fastedit pull --model mlx-8bit` fetches the model again. External server
instead of a local model: `fastedit edit ... --backend vllm --api-base
http://localhost:1234/v1` (or env: `FASTEDIT_BACKEND=vllm FASTEDIT_VLLM_API_BASE=...`).
## The three edit modes
Every edit targets a symbol fastedit finds by name with tree-sitter.
1. **`--after SYMBOL`** — insert the snippet verbatim below the symbol.
   0 tokens, instant.
```bash
fastedit edit app.py --after main --snippet 'def health_check(): return "ok"'
```
2. **`--replace SYMBOL`** (deterministic) — snippet lines matching the original
   act as context anchors; new lines are spliced between them. 0 tokens,
   instant. Handles ~74% of real edits.
```bash
fastedit edit app.py --replace process --snippet 'def process(data): return transform(data)'
```
3. **`--replace SYMBOL`** (model) — when anchors cannot resolve the edit, a
   1.7B merge model rewrites just the ~35-line chunk around the symbol.
   ~40 tokens, <1s.
```bash
fastedit edit api.py --replace process --snippet '
    try:
        #...
    except Error as e:
        return {"error": str(e)}
'
```
## Snippet idioms
- Keep-marker `# ... existing code ...` (short form `#...`; `// ...` in C-family)
  means "keep the untouched lines that belong here". Without an anchor line that
  matches the original body it is refused, never guessed. A new line that sets `x`
  replaces the kept line that sets `x`. If it also names `x` it is refused: use `--lines` to replace, or restate the kept line above it to add.
- Wrap shape — a couple of real anchor lines plus keep-markers:
```bash
fastedit edit src/app.py --replace handle_request --snippet '
    validate(data)
    #...
    logger.info("done")
'
```
- Whole replacement — include the header and full body to replace or rename it. A body-only
  edit preserves the signature; restating an original line makes it a partial edit. A function snippet with header and last line is
  the whole function: lines it leaves out are removed (a note says so from two on) or it is refused. Mark kept lines. In a class, table, key or CSS rule, send the changed and new members with a marker for the rest: a changed member is replaced whole (put a marker inside it to keep a part), a new one goes beside its neighbour in the snippet. Without a marker the snippet is the complete class; a missing or renamed member is refused.
- `--snippet @file.py` reads a file; `--snippet -` reads piped stdin until EOF
  (`FASTEDIT_STDIN_TIMEOUT_S`, default 60 seconds). A path that names an
  existing file is auto-read. Use `--snippet-is-literal` for literal text,
  including a snippet starting with Elixir `@doc`. `create --content` uses
  the same `@file`/`-` convention with `--content-is-literal`.
- Target one definition with `--replace` (overloads of one name count as one). `name@top` is the `name` that is no member (any command or tool that takes a symbol; not `rename`).
  The Python CLI refuses extra top-level statements. Use `--after` for other
  definitions and `--after-imports` for extra imports.
- An attached JSDoc or Elixir `@doc` can be replaced with its definition.
  If ownership is ambiguous, target both explicitly with `--lines FROM:TO`.
- `--after` blank-line seams — the snippet's own edge blank lines do not stack
  with the file’s separators. With no leading blank line, the leading seam
  mirrors the file’s gap after the anchor (at least one); at EOF it uses one.
- Literal commands (`--insert-after`, `--insert-before`, `--replace-literal`,
  `--lines` with a snippet) indent by one rule: a first line already indented
  is written verbatim; a column-0 first line takes the anchor's indentation on
  the first line only when later lines already sit at or below the anchor,
  else on every line (a note names the anchor and both readings). A tab/space
  mismatch between the anchor and the snippet is refused, file unchanged.
- Blank anchor lines and symbol names (`edit`: `--insert-after`/`-before`, `--replace-literal`, `--after`, `--replace`; batch `after`/`replace`: omit the key or use null) are refused. MCP `fast_edit` refuses whitespace-only `after`/`replace`; `""` means omitted.
## Commands
| Command | Purpose |
|---|---|
| `read <file>` | Structure: full content (small files) or symbol map with line ranges |
| `search <query> [path]` | Symbols, references, regex or hybrid matches (`--mode`, `--top-k`) |
| `diff <file>` | Unified diff vs a pre-edit backup (read-only). `--base last` (default) = the NEWEST backup, i.e. the last edit's change; `--base all` = every change still in the undo history — loss detection across edits |
| `edit <file>` | One edit: `--after` / `--replace SYMBOL` (auto-reindented to the target's level; `--indent N` overrides) + `--snippet`; hermetic 0-token primitives: `--insert-after`/`--insert-before LITERAL`, `--replace-literal LITERAL` (repeated lines: `#N` suffix or `--occurrence N`), `--lines FROM:TO --delete` (pure deletion) and `--lines FROM:TO --snippet '...'` (line-range replace); `--lines` prints the first and last line it targeted: check they are the ones you meant. In these line modes a column-0 snippet takes its anchor line's indentation; `--indent N` sets it (`--indent 0` dedents) |
| `batch-edit <file>` | Ordered edits to ONE file: `--edits` JSON list (`-` for stdin) of objects with `snippet` and optional `after`, `replace` or `preserve_siblings`; any other key (such as `lines`) is refused; batch files capped at 8 MiB |
| `lines-edit <file>` | Several line ranges in ONE all-or-nothing edit: `--edits` JSON list (`-` for stdin) of `{"lines": "FROM:TO", "snippet": "..."}` or `{"lines": "FROM:TO", "delete": true}`, plus an optional `"indent": N` beside a snippet. Ranges are numbered in the file as read, may not overlap, and the result is parse-checked once, so a paired open and close line can change together. 0 tokens |
| `multi-edit` | Edits across files, all-or-nothing: `--file-edits` JSON list; refuses two entries that name one file (same path, symlink, hard link, case variant) before writing anything |
| `append <file>` / `prepend <file>` | Add content at the end / at the start; hermetic boundary edit, no model, 0 tokens (plain text streams; structured files capped at 8 MiB) |
| `job plan <json>` | Create a deterministic batch job; inspect before apply/resume |
| `delete <file> <sym>` | Remove a symbol by AST; refuses while cross-file callers exist, or when the caller search fails (`--force` skips the check) |
| `move <file> <sym>` | Reorder within a file: `--after TARGET` |
| `rename <file> <old> <new>` | AST-verified rename in one file; strings/comments untouched (`--dry-run`) |
| `rename-all <dir> <old> <new>` | Rename across a tree; vendor/build dirs skipped (`--dry-run`, `--only kind`) |
| `move-to-file <sym> <src> <dst>` | Move a symbol to another file, rewrite importers (`--dry-run`, `--after`); for Python only, warns what the two files lack after the move (nothing is imported for you) |
| `create <file>` | New text file from `--content`, `--content-file` or stdin (`--force`, `--parents`); inline `--content` gets a final newline if missing, content read from a file or stdin gets none added and keeps its line endings |
| `duplicate <src> <dst>` | Byte-for-byte copy, binary-safe (`--force`, `--parents`) |
| `split <file> --out DIR` | Format-aware split: `--rows`, `--by heading`, `--by element`, `--lines` |
| `join PARTS... -o FILE` | Invert split via the manifest, or explicit parts in order |
| `undo <file>` | Revert the last edit byte-for-byte; repeat to step back |
| `pull --model M` | Download the merge model: `mlx-8bit` (Apple Silicon) or `bf16` (Linux/GPU) |
| `doctor` | Self-diagnostics: binaries, extras, model cache, MCP config, tldr |
| `mcp-install` | Write the MCP entry for Claude Code (`--scope user` or `project`) |
| `init` | One-shot setup: install the fastedit agent skill for your coding agent |
Workflow: `fastedit read` before writing, `--dry-run` where offered, then `fastedit diff` / `fastedit undo` to verify or step back. After SEVERAL edits on one file run `fastedit diff --base all` — the default diff base is the NEWEST backup (the last edit's change), so loss detection across the whole undo history needs `--base all` (base: the OLDEST backup). The history holds the newest 5 backups of a file for 24 hours: when the cap or the expiry dropped edits, `diff --base all` ends with a note counting them (also under "No changes detected"), and a diff with no backup left says so.
## Validation & retries
Every merged result is checked before anything is written:
- **Relative parse check** — the merged file's tree-sitter diagnostics are
  compared against the original's, never against an absolute "must parse clean"
  ideal. Pre-existing defects elsewhere are preserved traits; only *introduced*
  breakage is refused (`parse errors; refusing to write`).
- **Content-trait battery** — untouched lines must survive byte-exact: dropped,
  invented, reordered or selectively re-indented lines, and leaked `...`
  markers, all fail the merge.
- **Retry-until-valid** — a rejected attempt is retried with its failure reason
  appended, up to `FASTEDIT_MAX_RETRIES` attempts (default 8). On exhaustion
  the edit is refused and the file is left unchanged.
## Concurrency
FastEdit holds a per-file cross-process lock (kernel `flock` under
`~/.fastedit/locks/`) for the whole read→edit→write window. A second instance
exits 1 before anything is read or written:
`another fastedit instance (pid N, running Xs) is editing <path>; wait for it to finish — file unchanged`
The lock self-releases if the holder crashes; `--force` never bypasses it.
The stat guard (`file changed on disk since it was read`) covers non-fastedit writers.
One background process holds the merge model for every CLI command and MCP server, runs one merge at a time and
exits after 5 idle minutes (`FASTEDIT_MODEL_IDLE_S` of the last edit that used it). `FASTEDIT_SHARED_MODEL=0` loads it per command instead. Slots under
`~/.fastedit/limits/` cap loaded models (`max_model_instances`, 1) and big-file edits (`max_heavy_jobs`): busy slots queue
with a stderr line; past `slot_wait_timeout_s` (600s) it exits 1 — raise limits in `~/.fastedit/limits/limits.json`.
## Limits & constraints
- The model only ever sees a ~35-line chunk around the edit — never the file.
- Files >150 lines without a usable AST refuse whole-file merges: include a
  snippet line that matches the file (an anchor) so a window can be located.
- Backups: the newest 5 per file, pruned after 24h, under `~/.fastedit/backups`
  (`FASTEDIT_BACKUP_DIR`) — undo depth is bounded by both. Expired backups
  count against the cap; `undo` and `diff --base all` say how many earlier
  edits the cap or the expiry dropped, and a file whose backups all expired
  starts a fresh history.
- A write through a symlink changes its target and keeps the link (stderr
  note `<link> is a symlink; writing its target <file>`); a link and its
  target share one undo history.
- Unsupported extensions refuse symbol-targeted edits (no grammar = no AST);
  plain-text files need anchors for every edit.
- Not a formatter or linter (no style normalization, no auto-fixes); not a
  cross-file transaction (a crash mid-write can leave earlier targets written).
## Troubleshooting
| Error string | Fix |
|---|---|
| `another fastedit instance (pid N, running Xs) is editing <path>` | Wait for the holder; the lock self-releases if it dies, then re-run |
| `file changed on disk since it was read` | A non-fastedit writer changed the file; nothing was written; re-run against current content |
| `queued too long for a model/heavy slot` | Another fastedit process is holding all slots; wait, or raise `max_model_instances`/`max_heavy_jobs`/`slot_wait_timeout_s` in `~/.fastedit/limits/limits.json` |
| `parse errors; refusing to write` | The edit introduced new syntax errors; fix the snippet, or give lines that are valid only together in one `lines-edit`; the file is unchanged |
| `Symbol 'x' not found` | Check the name — the error lists available symbols; `fastedit read` shows the map |
| `contains a keep-marker but the edit cannot be placed deterministically` / `has no definition` | The refusal names the fix (more surrounding unique lines, or the full replacement); or use `--after` to insert |
| `the merge put the new snippet line ... outside the lines the snippet wrote around it` | The model placed a new line away from your anchors; nothing was written. Target one place with `--lines FROM:TO`, `--replace SYMBOL` or `--replace-literal` |
| `literal not found: <lit>` / `literal matches N lines` | The `--insert-after`/`--insert-before` anchor must equal one line's FULL STRIPPED content (`fastedit read` shows it); if ambiguous, add context or target the spot with `--lines FROM:TO --delete` |
| `needs a non-blank anchor line` / `needs a non-blank symbol name` | An empty or whitespace-only anchor, symbol or batch key is refused and the file is unchanged; give the real line or name |
| `holds N top-level statements` | `--replace` takes ONE definition: the snippet carries more than one unit. Use `--after <name>` for the extra unit (`--after-imports` for an import); overloads of one name are one definition |
| `entries N and M name the same file` | `multi-edit` refuses a repeated file (same path, symlink, hard link, case variant) before writing; put all of its edits in one entry |
| `indented with spaces but the snippet's later lines are indented with tabs` (or the reverse) | A literal command (`--insert-after`, `--replace-literal`, `--lines`) refuses a tab/space mismatch between the anchor and the snippet; indent the snippet with the file's own characters; the file is unchanged |
| `every merge attempt failed the content-faithfulness check` | A line was dropped, invented, re-indented or reordered, or a marker leaked (the CLI prints the reason of each attempt on stderr before this line; MCP returns only this text). Restate every original line the snippet keeps, or put a keep marker where unchanged lines belong; or use `--insert-after`/`--insert-before`/`--lines FROM:TO --delete`/`--replace-literal` |
| `every merge attempt failed the text-trait check` (or `the content-faithfulness or text-trait check` when both fired) | A file with no grammar (plain text): a count of lines, blank lines, words, characters or bytes in the merge left the range the snippet allows. Restate every original line the snippet keeps, or anchor the change with `--insert-after`/`--insert-before`/`--lines FROM:TO --delete`/`--replace-literal` |
| `No backup left for <file> to diff against` / `earlier edit(s) ... no longer in the undo history` | The history keeps the newest 5 backups of a file, for 24 hours; edits beyond that are gone from `diff` and `undo` (use git) |
| `chunk(s) failed validation (edit(s) N` | A batch (`batch-edit`, `multi-edit`) had chunks that failed the checks and nothing was written. Fix or drop the named edits, or use `edit FILE --lines FROM:TO` |
| `the search for callers of 'X' did not finish` or `failed` | `delete` could not check for callers and refused. Re-run, or pass `--force` once you have checked |
| `Model not found locally` | `fastedit pull --model mlx-8bit` (Apple Silicon) or `--model bf16` (Linux/GPU) |
| anything else | `fastedit doctor` |
## Install & update
Install or update: re-run the installer (Quickstart). It tracks `main` and
compares the installed skill byte for byte when `npx` is available. Check the
skill status line; a skipped, missing or stale skill does not fail installation.
PyPI `fastedits` is upstream; `--check` reports state and `--revert` restores upstream.
Agent skill: `fastedit init` (ships with the installed CLI; global+yes). From a clone:
`npx --yes skills add "<repo>/skills/fastedit" -g -a claude-code -y`.
MCP: `fastedit mcp-install` writes the Claude Code entry (12 `fast_*` tools).
