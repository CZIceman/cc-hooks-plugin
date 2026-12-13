#!/usr/bin/env bash
# Regrese (0.24.4): aktualizace pluginu v agy z hooks/pravidla-start.sh. Falešné agy zapíše, že bylo voláno;
# skutečný agy se nespouští. Konec kódem 1, když některý případ nesedí.
set -u
T="$(mktemp -d /tmp/test-agy-aktualizace.XXXXXX)"
trap 'rm -rf "$T"' EXIT
P="$(cd "$(dirname "$0")/.." && pwd)"
Z="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1] + "/.antigravity-plugin/plugin.json"))["version"])' "$P")"
I="$T/home/.gemini/config/plugins/marek-cc-hooks"
mkdir -p "$I/.antigravity-plugin" "$I/hooks" "$T/bin"
printf '#!/bin/sh\necho "$@" >> "%s/volano"\n' "$T" > "$T/bin/agy"
chmod +x "$T/bin/agy"
chyby=0
zkus() {  # $1 popis, $2 manifest v agy ("kopie" = stejný jako zdroj), $3 soubory 1/0, $4 čekáno
  rm -f "$T/volano" "$I/hooks/agy-guard.py" "$I/hooks/pretool-guard.py" "$I/hooks.json"
  if [ "$2" = kopie ]; then cp "$P/.antigravity-plugin/plugin.json" "$I/.antigravity-plugin/plugin.json"
  else printf '%b' "$2" > "$I/.antigravity-plugin/plugin.json"; fi
  [ "$3" = 1 ] && touch "$I/hooks/agy-guard.py" "$I/hooks/pretool-guard.py" "$I/hooks.json"
  echo '{"source":"startup"}' | HOME="$T/home" PATH="$T/bin:$PATH" bash "$P/hooks/pravidla-start.sh" >/dev/null 2>&1
  sleep 1
  if [ -s "$T/volano" ]; then v=install; else v=nic; fi
  if [ "$v" = "$4" ]; then echo "OK    $1 -> $v"; else echo "CHYBA $1 -> $v (čekáno $4)"; chyby=$((chyby + 1)); fi
}
zkus "starší 0.24.0" '{"version": "0.24.0"}' 1 install
zkus "novější 99.0.0" '{"version": "99.0.0"}' 1 nic
zkus "novější 99.0.0 bez strážce" '{"version": "99.0.0"}' 0 nic
zkus "novější 99.0.0 na dvou řádcích" '{"version":\n  "99.0.0"}' 1 nic
zkus "stejná $Z úplná" kopie 1 nic
zkus "stejná $Z bez strážce" kopie 0 install
zkus "stejná $Z jiný manifest" "{\"version\": \"$Z\", \"skills\": 1}" 1 install
zkus "poškozený manifest" 'nejson' 1 install
echo "agy-aktualizace: selhalo $chyby"
[ "$chyby" = 0 ]
