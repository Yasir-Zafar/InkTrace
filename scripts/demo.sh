#!/usr/bin/env bash
set -euo pipefail

# The Nix dev shell puts src/ on PYTHONPATH without installing the command.
if ! command -v inktrace >/dev/null 2>&1; then
  inktrace() { python -m inktrace "$@"; }
fi

root="$(cd "$(dirname "$0")/.." && pwd)"
work="${root}/.demo"
rm -rf "$work"
mkdir -p "$work/copies"

inktrace --db "$work/inktrace.db" keygen --out "$work/key.hex"
doc_id="$(inktrace --db "$work/inktrace.db" doc add --title "Project Lighthouse" --file "$root/examples/memo.txt")"
inktrace --db "$work/inktrace.db" recipients add --doc "$doc_id" --from-csv "$root/examples/recipients.csv"
inktrace --db "$work/inktrace.db" embed --doc "$doc_id" --file "$root/examples/memo.txt" --key "$work/key.hex" --out-dir "$work/copies"
first_copy="$(find "$work/copies" -name '*.txt' | head -n 1)"
head -c 4000 "$first_copy" > "$work/leak.txt"
inktrace --db "$work/inktrace.db" trace --file "$work/leak.txt" --key "$work/key.hex"
