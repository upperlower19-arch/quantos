#!/usr/bin/env bash
# Push QuantOS to GitHub — works around ~/.config owned by root
set -euo pipefail

export GH_CONFIG_DIR="${GH_CONFIG_DIR:-$HOME/.local/gh-config}"
mkdir -p "$GH_CONFIG_DIR"

cd "$(dirname "$0")/.."

echo "Using GH config: $GH_CONFIG_DIR"
echo ""

if ! GH_CONFIG_DIR="$GH_CONFIG_DIR" gh auth status >/dev/null 2>&1; then
  echo "Log in to GitHub (paste your ghp_ token when prompted):"
  GH_CONFIG_DIR="$GH_CONFIG_DIR" gh auth login --hostname github.com --git-protocol https --web=false
fi

GH_CONFIG_DIR="$GH_CONFIG_DIR" gh auth setup-git

echo ""
echo "Pushing to https://github.com/upperlower19-arch/quantos ..."
git push -u origin main

echo ""
echo "Done! View at: https://github.com/upperlower19-arch/quantos"
