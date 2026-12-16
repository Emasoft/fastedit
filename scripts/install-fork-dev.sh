#!/usr/bin/env bash
# DEVELOPER INSTALLER OF A FORK: Emasoft/fastedit, an independent fork of
# parcadei/fastedit. It does everything install-fork.sh does (the fork, the merge
# model, the full tree-sitter grammar pack, the agent skill) and then installs the
# development libraries and dependencies (pytest, ruff, the extras) into the
# checkout's .venv. It runs LOCALLY, from a checkout of the fork, or REMOTELY
# (curl | bash), in which case it clones the fork to ~/.fastedit/dev first
# (FASTEDIT_DEV_DIR moves it).
set -euo pipefail

FORK_URL="https://github.com/Emasoft/fastedit"

case " $* " in
  *" -h "*|*" --help "*)
    cat <<'HELP'
Developer installer of Emasoft's FORK of fastedit (independent of upstream).
Runs locally (from a checkout of the fork) or remotely (curl | bash; the fork
is cloned to ~/.fastedit/dev, or to FASTEDIT_DEV_DIR).

It runs scripts/install-fork.sh with the arguments given here, then
`uv sync` in the checkout to install the development dependencies.
For the options, see: scripts/install-fork.sh --help
HELP
    exit 0
    ;;
esac

src=""
self="${BASH_SOURCE[0]:-}"
if [[ -n "$self" && -f "$self" ]]; then
  root="$(cd "$(dirname "$self")/.." && pwd)"
  if [[ -f "$root/scripts/install-fork.sh" && -f "$root/pyproject.toml" ]]; then
    src="$root"
  fi
fi

dry_run=0
install_only=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=1 ;;
    --check|--revert) install_only=1 ;;
  esac
done

if [[ -n "$src" ]]; then
  echo "fastedit FORK developer installer (local checkout: $src)"
else
  src="${FASTEDIT_DEV_DIR:-$HOME/.fastedit/dev}"
  echo "fastedit FORK developer installer (remote; checkout: $src)"
  if [[ -d "$src/.git" ]]; then
    echo "+ git -C $src pull --ff-only"
    [[ "$dry_run" -eq 1 ]] || git -C "$src" pull --ff-only
  else
    echo "+ git clone $FORK_URL $src"
    [[ "$dry_run" -eq 1 ]] || git clone "$FORK_URL" "$src"
  fi
  if [[ "$dry_run" -eq 1 && ! -f "$src/scripts/install-fork.sh" ]]; then
    echo "+ bash $src/scripts/install-fork.sh $*"
    echo "+ uv sync (development dependencies, in $src)"
    exit 0
  fi
fi

bash "$src/scripts/install-fork.sh" "$@"
if [[ "$install_only" -eq 1 ]]; then
  exit 0
fi

extras="--extra mcp --extra all-grammars"
if [[ "$(uname -s)" == "Darwin" && "$(uname -m)" == "arm64" ]]; then
  extras="$extras --extra mlx"
elif [[ "$(uname -s)" == "Linux" ]] && command -v nvidia-smi >/dev/null 2>&1; then
  extras="$extras --extra vllm"
fi
echo "+ uv sync $extras   (development dependencies, in $src)"
if [[ "$dry_run" -eq 0 ]]; then
  # shellcheck disable=SC2086  # extras is a list of flags
  (cd "$src" && uv sync $extras)
fi
