# Contributing to FastEdit

## Development setup

```bash
git clone https://github.com/Emasoft/fastedit && cd fastedit
uv sync --extra mlx --extra mcp --extra all-grammars
uv run pytest -q
```

Extras are platform-marked in `pyproject.toml`, so this same command works everywhere: `mlx` resolves on macOS (Apple Silicon) only, `vllm` on Linux only, `mcp` (the MCP Python SDK) anywhere, and `all-grammars` adds the offline tree-sitter grammar pack. `uv sync` also installs the `dev` group (pytest, ruff).

Concurrent-instance safety lives in `src/fastedit/file_lock.py` — read its module docstring before touching the edit path: the lock file is never unlinked (release is unlock + close only, dodging the unlink race) and acquisition is reentrant per process, so nested acquires can't self-deadlock.

Run the CLI under development as `uv run fastedit ...` or `.venv/bin/fastedit ...` (the repo's own virtual environment). Do not run `scripts/install-fork.sh --dev` from your checkout just to try a change: it installs the user-wide `fastedit` editable from that checkout, so every agent and shell on the machine then runs your live, possibly uncommitted tree (the installer warns about this on stderr, issue 44). Without `--dev` a checkout install is a built copy and safe. If that happened, re-run the installer one-liner from `main`, or `--revert`.

`.scratch/` holds pytest output (temp trees of the suite). It is gitignored and safe to delete.

## Tests

The suite runs in three runtime tiers (pytest markers; heavy tiers are deselected from the default run so it stays hermetic):

```bash
uv run pytest -q                                            # default tier: hermetic unit/integration suite (~2 min, never loads the model, never touches the network)
uv run pytest -m llm                                        # llm tier: adds real-model tests (needs the mlx extra + `fastedit pull`)
FASTEDIT_RUN_STRESS=1 uv run pytest -m "llm and stress" -q  # stress tier: adds the 100MB real-LLM stress suites (~1-2 h)
```

- The default tier never loads the model and never touches the network.
- The `llm` tier drives the real trained 1.7B model end-to-end — there is no fake LLM anywhere on the LLM path.
- Stress cases additionally require `FASTEDIT_RUN_STRESS=1`; without it they skip loudly, even under `-m llm`.
- The suite sets `FASTEDIT_BACKUP_DIR` itself, so test runs never write into `~/.fastedit/backups`.

Lint before pushing:

```bash
uv run ruff check .
```

(`tests/golden/**` is excluded from ruff — those are committed data fixtures that deliberately contain syntax defects.)

## Releases

This is a fork that shares its package name with upstream. Every release version carries the `+fork` suffix in `pyproject.toml` (for example `0.8.0+fork`), and the `Private :: Do Not Upload` classifier must stay: it makes PyPI refuse an upload. Never publish this fork to PyPI.

## The installer: `scripts/install-fork.sh`

This fork is not published to PyPI: the `fastedits` name there is upstream's, and this script **is** the fork's distribution mechanism. The one-liner builds and installs from a managed clone; run from a checkout, the script installs a built copy of that tree (add `--dev` for an editable install). There is also a revert:

- **Inside a checkout** — the working tree the script sits in is the install source, installed as a built copy: later edits to the tree do not reach the installed `fastedit` until you re-run the script. Add `--dev` to install the tree editable instead. `--ref` has no effect there.
- **Standalone** (the curl one-liner, no clone beside the script) — the installer keeps a **managed clone** at `~/.fastedit/src` (override: `FASTEDIT_CLONE_DIR`). It clones `main` on the first run, then fetches and hard-resets it on every later run; `--ref` names another branch. A `FASTEDIT_CLONE_DIR` tree with uncommitted changes is refused, never reset.
- **Revert** (`--revert`) — uninstalls the fork, reinstalls upstream `fastedits` from PyPI, and removes the managed clone and the agent skill; it never touches model weights.

There is no source menu: where the script sits decides. `--dev` installs a checkout editable (no effect outside one). `--check` prints a read-only state report and exits.

### The grammar prompt

The one question the installer asks:

```
Install all grammars? (offline 173-language tree-sitter pack — every tree-sitter-supported format works) [Y/n]
```

There is no question and no opt-out: the `all-grammars` extra is always installed, and so is the merge model. `--no-model` and `--all-grammars no` are refused unless `FASTEDIT_INSTALL_TESTING=1`, which exists for this repo's tests and container checks. `--revert` installs neither.

### Preflight, sweep, postflight

Before anything is touched, the script reports:

- every installed `fastedits` (uv tool, pipx, pip) plus which `fastedit` binary wins on PATH right now;
- every model cache under `~/.cache/fastedit/models`, labelled **VALID** (holds `*.safetensors`) or **STALE** (a partial download);
- a warning if `uv` is older than 0.5, where bracket extras on a tool install may be silently dropped.

It then **sweeps** every install method (uv tool, pipx, pip) before installing, so no leftover install shadows the new one. **STALE caches are removed** — asked on a terminal `[Y/n]`, removed by default without one, printed as "would remove" by `--dry-run` — so the next pull reinstalls cleanly; **VALID caches are kept**, because they are shared between fork and upstream. `--revert` keeps every cache. After installing, the **postflight** resolves the `fastedit` that actually wins on PATH and confirms it lists the fork subcommands (`create`, `duplicate`, `split`, `join`), warning about shadowed binaries. It also installs the **agent skill** (`skills/fastedit`) with the Vercel skills CLI, from the same clone the package comes from — `npx --yes skills add <install_source>/skills/fastedit -g -a claude-code -y` — and compares the installed `~/.claude/skills/fastedit/SKILL.md` with that source byte for byte. A missing `npx` or a failed install only warns (never fails the installer), `--no-skill` skips the axis, and the postflight reports the result (`agent skill: installed (claude-code, global), identical to <source>` / `NOT CURRENT` / `NOT FOUND` / `skipped`); `--revert` removes the skill best-effort.

### Extras, platform mapping, model

By default the script installs **every extra this platform can install** — `mlx,mcp` on Darwin/arm64, `vllm,mcp` on Linux with an NVIDIA driver, `mcp` elsewhere — because the extras are not co-installable across platforms and an extras-less install leaves the downloaded merge model unloadable. `--extras LIST` overrides this; the model is pulled either way. The model pull itself (`fastedit pull`) picks `mlx-8bit` on Apple Silicon and `bf16` on Linux/GPU; `--no-model` skips the 1.8 GB `mlx-8bit` download (the stale-cache cleanup still runs).

### Cross-platform notes

- **Windows**: run the script under Git Bash/WSL (bash required, no native path).
- **macOS** ships no `timeout`; the script uses `gtimeout` (coreutils) when present and runs network-bounded commands unbounded otherwise — the bound is a safety net for a hung network call, not a correctness requirement.

## Boundary commands and repository jobs

`append`, `prepend` and the `fastedit job` subcommands are documented in the README's **Boundary and repository jobs** section; update that section when their behaviour changes.

## Pull requests

1. Branch from the current default branch and keep the change focused.
2. Make `uv run ruff check .` and `uv run pytest -q` green; run `uv run pytest -m llm` if you touched anything on the model path.
3. If you changed `scripts/install-fork.sh`, add or adjust its contract tests in `tests/test_install_fork_script.py` — they drive the real script, so keep real-run cases hermetic (stubbed `uv`/`pipx`/`fastedit` on PATH, `HOME` pointed at a temp dir, an explicit `--ref` so no network call is made).
4. Push your branch and open a PR against `main` of the fork's repo. Running `scripts/install-fork.sh` from your clone installs a built copy of your working tree, so it tests your branch end-to-end (add `--dev` only if you want the editable, live-tree install). The fork is never published to PyPI.
