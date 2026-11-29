#!/usr/bin/env bash
# Live class demo. Prints each command, waits for Enter, then runs it.
# Run from the repo root inside the dev shell:  bash refs/demo-live.sh
set -uo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
work="$root/.demo/live"
rm -rf "$work"
mkdir -p "$work"
cd "$work" || exit 1
cp "$root/examples/memo.txt" "$root/examples/recipients.csv" .

it() { python -m inktrace --db demo.db "$@"; }

step() {
  echo
  printf '\033[1m## %s\033[0m\n' "$1"
  shift
  printf '\033[36m$ %s\033[0m' "$*"
  read -r _
  eval "$@"
}

clear
echo "InkTrace demo - press Enter to run each step"

step "1. Sender makes a secret key" \
  "it keygen --out key.hex"
step "2. Register the confidential memo" \
  "it doc add --title 'Project Lighthouse' --file memo.txt"
step "3. Add 5 recipients" \
  "cat recipients.csv && it recipients add --doc 1 --from-csv recipients.csv"
step "4. Make one copy per recipient" \
  "it embed --doc 1 --file memo.txt --key key.hex --out-dir copies"
step "5. Copies look the same..." \
  "head -n 6 copies/1-1-Amina_Rahman.txt; echo ---; head -n 6 copies/1-2-Bilal_Khan.txt"
step "6. ...but the bytes differ" \
  "cmp copies/1-1-Amina_Rahman.txt copies/1-2-Bilal_Khan.txt"
step "7. The hidden characters, made visible" \
  "it inspect --file copies/1-2-Bilal_Khan.txt 2>/dev/null | head -n 2 | cut -c1-120"
step "8. Bilal leaks his copy - trace it" \
  "it trace --file copies/1-2-Bilal_Khan.txt --key key.hex"
step "9. He leaks only one paragraph" \
  "sed -n 7,11p copies/1-2-Bilal_Khan.txt > paragraph.txt && it trace --file paragraph.txt --key key.hex"
step "10. Attacker forges codes with their own key" \
  "cp demo.db attacker.db && it keygen --out fake.hex >/dev/null && python -m inktrace --db attacker.db embed --doc 1 --file memo.txt --key fake.hex --out-dir forged >/dev/null && it trace --file forged/1-5-Omar_Siddiqui.txt --key key.hex"
step "11. Two people mix their copies" \
  "{ head -n 20 copies/1-1-Amina_Rahman.txt; tail -n +21 copies/1-3-Chen_Wei.txt; } > merged.txt && it trace --file merged.txt --key key.hex"
step "12. What Gmail and Word do: drop U+200B" \
  "sed 's/\xe2\x80\x8b//g' copies/1-2-Bilal_Khan.txt > gmail.txt && it trace --file gmail.txt --key key.hex"
step "13. Limit: someone who knows strips everything" \
  "it strip --file copies/1-2-Bilal_Khan.txt --out stripped.txt && it trace --file stripped.txt --key key.hex"
step "14. Web page (Ctrl+C to stop)" \
  "echo 'Open http://127.0.0.1:5000' && it web --key key.hex"
