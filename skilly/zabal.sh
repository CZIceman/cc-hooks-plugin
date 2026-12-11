#!/usr/bin/env bash
# Zabalí vlastní skilly z repa do zipů pro ruční nahrání do claude.ai (Customize → Skills).
# Použití: bash skilly/zabal.sh [cílová složka] [jméno skillu…]
#   bez jmen zabalí všechny ze skilly/ a skilly-claude/; výchozí složka ~/Archiv/skilly-k-nahrani.
# Zip má tvar <jméno>/SKILL.md (+ další soubory). Složka agents/ (nastavení pro Codex) do zipu nejde.
# Existující zip se nepřepíše.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cil="${1:-$HOME/Archiv/skilly-k-nahrani}"
shift || true
mkdir -p "$cil"
cil="$(cd "$cil" && pwd)"
shopt -s nullglob
datum="$(date +%F)"
jmena=("$@")
if [ ${#jmena[@]} -eq 0 ]; then
  for d in "$repo"/skilly/*/ "$repo"/skilly-claude/*/; do jmena+=("$(basename "$d")"); done
fi
for n in "${jmena[@]}"; do
  zdroj=""
  for k in skilly skilly-claude; do [ -f "$repo/$k/$n/SKILL.md" ] && zdroj="$repo/$k"; done
  [ -n "$zdroj" ] || { echo "CHYBA: skill $n v repu není" >&2; exit 1; }
  zip_="$cil/$n-$datum.zip"
  if [ -e "$zip_" ]; then echo "přeskočeno (už existuje): $zip_"; continue; fi
  (cd "$zdroj" && zip -qrX "$zip_" "$n" -x "$n/agents/*" "*/__pycache__/*")
  echo "zabaleno: $zip_"
done
