#!/bin/bash
# Runs main.py every time it's called, but prevents overlapping runs.
# Called from cron every 10 minutes.

cd "$(dirname "$0")" || exit 1

# Read a single-line setting from .env
env_value() { grep -m1 "^$1=" .env 2>/dev/null | cut -d= -f2-; }

LOCK_FILE="/tmp/lead_bot.lock"
LOG_FILE="$(env_value LOG_FILE)"
LOG_FILE="${LOG_FILE:-/tmp/lead_bot.log}"
PYTHON_BIN="$(env_value PYTHON_BIN)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if [ -f "$LOCK_FILE" ]; then
    exit 0
fi
touch "$LOCK_FILE"
trap "rm -f '$LOCK_FILE'" EXIT

"$PYTHON_BIN" main.py --days 2 >> "$LOG_FILE" 2>&1
