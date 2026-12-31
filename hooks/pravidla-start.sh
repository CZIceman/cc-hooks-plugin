#!/usr/bin/env bash
# SessionStart hook (plugin, Claude Code i Codex) — při startu, obnově i po zhuštění kontextu zapíše
# globální pravidla do souboru, který aplikace sama načte celý při startu každé session:
#   Claude Code: ~/.claude/rules/marek-cc-hooks.md (pravidla.txt; dostane ho i každý subagent),
#   Codex:       ~/.codex/AGENTS.md (codex/AGENTS.md + místní doplněk stroje).
#
# Proč soubor, ne výstup hooku (od 0.22.0, Marek 11. 12. 2026): Claude Code z hooku vloží nejvýš
# 10 000 znaků, delší výstup uloží jinam a session dostane jen 2 kB náhledu; pravidla měla 15 700 znaků,
# takže session znala jen první tři sekce. Subagent výstup SessionStart nedostane vůbec. Codex výstup
# hooku zkrátí (u 2 977 tokenů vypadl prostředek) a po každé aktualizaci pluginu hooky nespustí, dokud je
# někdo neschválí. Soubory pravidel (~/.claude/rules, ~/.codex/AGENTS.md) se načtou celé, v Claude Code
# i subagentům a znovu po zhuštění, v Codexu i bez schválených hooků (ověřeno 11. 12. 2026).
# Claude Code zapisuje i soubor pro Codex, takže pravidla Codexu na stroji s Claude Code jsou aktuální,
# i když hooky Codexu čekají na schválení.
#
# Cizí soubor (bez značky pluginu) se nepřepíše; pak hook pravidla vypíše postaru jako výstup.
# Stdout jen připomínka po zhuštění. Nikdy nesmí rozbít start session.
set -uo pipefail
vstup="$(cat 2>/dev/null)"
d="$(dirname "${BASH_SOURCE[0]}")"
verze_pluginu() { sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([0-9.]*\)".*/\1/p' "$1" 2>/dev/null | head -1; }
VERZE="$(verze_pluginu "$d/../.claude-plugin/plugin.json")"
# Znění „Pravidla pluginu marek-cc-hooks“ (od 0.28.1) pluginy do 0.28.0 neznají, berou soubor za cizí a nepřepíšou ho.
ZNACKA='<!-- Pravidla pluginu marek-cc-hooks '"${VERZE:-0}"' (hooks/pravidla-start.sh): ruční úpravy přepíše další start session. Zdroj: repo CZIceman/cc-hooks-plugin. -->'

# novejsi A B: A je vyšší verze než B; prázdné B = nejstarší
novejsi() { [ -n "$1" ] && [ "$1" != "${2:-0}" ] && [ "$(printf '%s\n%s\n' "$1" "${2:-0}" | sort -V | tail -1)" = "$1" ]; }

# Od 0.28.0: je-li na stroji repo pluginu s novější verzí, session to řekne (0.27.7–0.27.11 se od
# 25. 12. 2026 k session nedostaly a nikdo to nevěděl). Od 0.28.1 i v Codexu.
hlas_verzi() {
  local v; v="$(verze_pluginu "${MAREK_HOOK_REPO:-$HOME/cc-hooks-plugin}/.claude-plugin/plugin.json")"
  novejsi "$v" "$VERZE" && printf 'Tato session má plugin marek-cc-hooks %s, v repu je %s. Marek o tom má vědět: pravidla v této session jsou starší.\n' "${VERZE:-neznámé verze}" "$v"
}

# zapis CÍL ZDROJ: zapíše ZDROJ (soubor) do CÍLE se značkou; jen když CÍL neexistuje nebo nese značku
# pluginu (i starou z verzí do 0.16.1). Stejný obsah nepřepisuje. Návrat 1 = nezapsáno.
zapis() {
  # Zámek od 0.28.1: dva současné starty by jinak mohly po kontrole verze přepsat novější pravidla staršími.
  # Zapsaná pravidla jsou důležitější než zámek: nejde-li založit nebo získat do 2 s, zapíše se bez něj.
  local zamek="${XDG_RUNTIME_DIR:-/tmp}/marek-cc-hooks-$(id -u).lock"
  if command -v flock >/dev/null 2>&1 && ( : >>"$zamek" ) 2>/dev/null; then
    ( flock -w 2 9; zapis_pod_zamkem "$1" "$2" ) 9>>"$zamek"
  else
    zapis_pod_zamkem "$1" "$2"
  fi
}
zapis_pod_zamkem() {
  local cil="$1" zdroj="$2" adr tmp
  [ -r "$zdroj" ] || return 1
  if [ -e "$cil" ] && ! grep -q -e 'Pravidla pluginu marek-cc-hooks' -e 'Spravuje plugin marek-cc-hooks' -e 'Generuje plugin marek-cc-hooks' "$cil" 2>/dev/null; then
    return 1
  fi
  # Od 0.28.0: starší plugin nepřepíše pravidla od novějšího (31. 12. 2026 vrátil Claude 0.27.6 pravidla Codexu
  # z 0.27.11 zpět). Návrat ke starší verzi = git revert s vyšším číslem verze. Neznámá vlastní verze (chybí nebo je
  # poškozený plugin.json) se bere jako nejstarší.
  local tam
  tam="$(sed -n '1s/.*marek-cc-hooks \([0-9][0-9.]*\) .*/\1/p' "$cil" 2>/dev/null)"
  novejsi "$tam" "$VERZE" && return 0
  adr="$(dirname "$cil")"
  mkdir -p "$adr" 2>/dev/null || return 1
  tmp="$(mktemp "$adr/.marek-cc-hooks.XXXXXX" 2>/dev/null)" || return 1
  { printf '%s\n\n' "$ZNACKA"; cat "$zdroj"; } > "$tmp" 2>/dev/null || { rm -f "$tmp"; return 1; }
  if cmp -s "$tmp" "$cil"; then rm -f "$tmp"; return 0; fi
  mv -f "$tmp" "$cil" 2>/dev/null || { rm -f "$tmp"; return 1; }
}

# Obsah pro Codex: codex/AGENTS.md bez komentářů + místní doplněk stroje (~/.config/marek-hooks/codex-mistni.md).
codex_obsah() {
  local a="$d/../codex/AGENTS.md" m="$HOME/.config/marek-hooks/codex-mistni.md"
  [ -r "$a" ] || return 1
  grep -v '^<!--' "$a"
  [ -r "$m" ] && { printf '\n'; cat "$m"; }
  return 0
}

codex_home="${CODEX_HOME:-$HOME/.codex}"
codex_tmp="$(mktemp "${TMPDIR:-/tmp}/marek-cc-hooks-codex.XXXXXX" 2>/dev/null)" || codex_tmp=""
[ -n "$codex_tmp" ] && codex_obsah > "$codex_tmp" 2>/dev/null || { rm -f "$codex_tmp"; codex_tmp=""; }
trap 'rm -f "$codex_tmp"' EXIT

kompakt=0
grep -q '"source"[[:space:]]*:[[:space:]]*"compact"' <<<"$vstup" 2>/dev/null && kompakt=1

if [[ ${MAREK_HOOK_KLIENT:-} == codex ]]; then
  if ! { [ -n "$codex_tmp" ] && zapis "$codex_home/AGENTS.md" "$codex_tmp"; }; then
    [ -n "$codex_tmp" ] && cat "$codex_tmp"   # nouzově postaru: výstup hooku
  fi
  hlas_verzi
  if [ "$kompakt" = 1 ]; then
    printf '%s\n' '[Po zhuštění kontextu] Přečti HANDOFF.md v projektu, je-li. Ověř stav běžících delegací podle jejich ID a pokračuj od uvedeného kroku.'
  fi
  exit 0
fi

if ! zapis "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/rules/marek-cc-hooks.md" "$d/pravidla.txt"; then
  [ -r "$d/pravidla.txt" ] && cat "$d/pravidla.txt"   # nouzově postaru: výstup hooku
fi
# Codex na tomto stroji: pravidla aktuální i bez schválených hooků Codexu.
[ -d "$codex_home" ] && [ -n "$codex_tmp" ] && zapis "$codex_home/AGENTS.md" "$codex_tmp"
# Antigravity (od 0.24.0): agy si plugin při instalaci kopíruje do ~/.gemini/config/plugins a sám ho z místní
# instalace neaktualizuje. Je-li tam marek-cc-hooks ve starší verzi, nebo ve stejné verzi neúplný či jiný
# (chybí strážce, hooks.json, liší se manifest), nainstaluje se znovu odsud (na pozadí, start session nečeká).
# Novější instalaci (starší session se starší kopií pluginu) nepřepíše. Kde plugin v agy není, nic nedělá.
agy_dir="$HOME/.gemini/config/plugins/marek-cc-hooks"
agy_bin="$(command -v agy 2>/dev/null || printf '%s' "$HOME/.local/bin/agy")"
if [ -d "$agy_dir" ] && [ -x "$agy_bin" ] && [ -r "$d/agy-guard.py" ] && python3 - "$d/.." "$agy_dir" <<'PY' 2>/dev/null
import json, os, sys
zde, tam = sys.argv[1], sys.argv[2]
man = "/.antigravity-plugin/plugin.json"
verze = lambda v: tuple(int(x) if x.isdigit() else 0 for x in str(v).split("."))
v_zde = verze(json.load(open(zde + man))["version"])
try:
    v_tam = verze(json.load(open(tam + man))["version"])
except Exception:
    sys.exit(0)  # poškozený nebo chybějící manifest v agy: přeinstalovat
if v_tam != v_zde:
    sys.exit(0 if v_tam < v_zde else 1)
uplne = all(os.path.isfile(tam + f) for f in ("/hooks/agy-guard.py", "/hooks/pretool-guard.py", "/hooks.json"))
sys.exit(0 if not uplne or open(zde + man, "rb").read() != open(tam + man, "rb").read() else 1)
PY
then
  ( cd /tmp && setsid timeout 120 "$agy_bin" plugin install "$(cd "$d/.." && pwd)" </dev/null >/dev/null 2>&1 & ) 2>/dev/null
fi
hlas_verzi
# Od 0.13.0: po zhuštění kontextu (source "compact") připomenout, jak navázat (Marek 20. 11. 2026).
if [ "$kompakt" = 1 ]; then
  printf '\n[Po zhuštění kontextu] Nejdřív přečti stavový soubor práce (HANDOFF.md v projektu, je-li) a ověř běžící delegace a budíky (CronList); pak pokračuj tam, kde jsi skončil, bez dotazů. Detaily jsou v přepisu session (cesta ve shrnutí).\n'
fi
exit 0
