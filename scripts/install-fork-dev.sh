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
--ref BRANCH selects the branch of the remote checkout (not allowed locally).
--check and --revert only run the installer: they never clone, pull or sync.
For the other options, see: scripts/install-fork.sh --help
HELP
    exit 0
    ;;
esac

dry_run=0
install_only=0
ref=""
prev=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=1 ;;
    --check|--revert) install_only=1 ;;
  esac
  [[ "$prev" == "--ref" ]] && ref="$arg"
  prev="$arg"
done

src=""
local_checkout=0
self="${BASH_SOURCE[0]:-}"
if [[ -n "$self" && -f "$self" ]]; then
  root="$(cd "$(dirname "$self")/.." && pwd)"
  if [[ -f "$root/scripts/install-fork.sh" && -f "$root/pyproject.toml" ]]; then
    src="$root"
    local_checkout=1
  fi
fi

if [[ "$local_checkout" -eq 1 ]]; then
  if [[ -n "$ref" ]]; then
    echo "error: --ref selects the branch of the remote checkout; from a local checkout, check out the branch yourself." >&2
    exit 1
  fi
  echo "fastedit FORK developer installer (local checkout: $src)"
else
  src="${FASTEDIT_DEV_DIR:-$HOME/.fastedit/dev}"
  echo "fastedit FORK developer installer (remote; checkout: $src)"
  if [[ "$install_only" -eq 1 ]]; then
    # A read-only report or a revert must not depend on, or change, the checkout.
    if [[ ! -f "$src/scripts/install-fork.sh" ]]; then
      echo "error: no developer checkout at $src. Use the user installer for this: curl -fsSL ${FORK_URL}/raw/main/scripts/install-fork.sh | bash -s -- $*" >&2
      exit 1
    fi
  elif [[ -d "$src/.git" ]]; then
    if [[ -n "$ref" ]]; then
      echo "+ git -C $src fetch origin $ref && git -C $src checkout -B $ref FETCH_HEAD"
      if [[ "$dry_run" -eq 0 ]]; then
        git -C "$src" fetch origin "$ref"
        git -C "$src" checkout -B "$ref" FETCH_HEAD
      fi
    else
      echo "+ git -C $src pull --ff-only"
      [[ "$dry_run" -eq 1 ]] || git -C "$src" pull --ff-only
    fi
  else
    branch_args=()
    [[ -z "$ref" ]] || branch_args=(--branch "$ref")
    echo "+ git clone ${branch_args[*]:-} $FORK_URL $src"
    [[ "$dry_run" -eq 1 ]] || git clone ${branch_args[@]+"${branch_args[@]}"} "$FORK_URL" "$src"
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
