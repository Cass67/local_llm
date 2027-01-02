#!/usr/bin/env bash
# Seed the bind-mounted config dirs for OpenCode Web.
# Safe to re-run: existing config is never overwritten.
#
# Usage: scripts/agents-init.sh [config-dir]

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_DIR="${1:-${AGENTS_CONFIG_DIR:-$HOME/.config/local_llm/agents}}"

mkdir -p "$CONFIG_DIR/opencode" "$CONFIG_DIR/opencode-data" \
  "$CONFIG_DIR/forge/providers" "$CONFIG_DIR/forge-state"

seed() {
  local src="$1" dest="$2"
  if [[ -e "$dest" ]]; then
    echo "keep  $dest"
  else
    cp "$src" "$dest"
    echo "seed  $dest"
  fi
}

seed "$REPO_DIR/agents/opencode.json" "$CONFIG_DIR/opencode/opencode.json"
seed "$REPO_DIR/agents/forge/config.toml" "$CONFIG_DIR/forge/config.toml"
seed "$REPO_DIR/agents/forge/providers/localllm.toml" "$CONFIG_DIR/forge/providers/localllm.toml"

if ! AGENTS_CONFIG_DIR="$CONFIG_DIR" python3 "$REPO_DIR/scripts/model-switch.py" sync; then
  echo "note: no running model to read limits from --"
  echo "      run 'scripts/model-switch.py sync' once one is up"
fi

echo
echo "Agent config dir: $CONFIG_DIR"
echo "Set AGENTS_CONFIG_DIR in .env to override."
