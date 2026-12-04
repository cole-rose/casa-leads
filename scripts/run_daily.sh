#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")/.."

mkdir -p logs/runs
ts="$(date +'%Y-%m-%d_%H-%M-%S')"
out="logs/runs/${ts}.log"

{
  echo "=== Daily run started: $(date) ==="
  python main.py --days 1
  echo "=== Daily run finished: $(date) ==="
} >> "$out" 2>&1

cp "$out" logs/latest.log
