#!/usr/bin/env python3
"""Strážce marek-cc-hooks pro Antigravity CLI (agy), od 0.24.0.

Převodník: vstup PreToolUse z Antigravity (toolCall.name, toolCall.args) přeloží do tvaru Claude Code,
zavolá týž strážce pretool-guard.py a jeho rozhodnutí vrátí ve tvaru Antigravity ({"decision", "reason"}).
Pravidla rizika jsou tak jen na jednom místě.

Ověřeno na agy 1.5.30 (13. 12. 2026, testovací plugin):
- `deny` s důvodem akci zastaví a agent důvod vidí („tool call denied by pre-tool hook: …“);
- `ask` v režimu auto (výchozí pro `agy -p`) příkaz spustí bez ptaní, proto se riziko vrací jako `deny`
  s radou jako u Codexu (Marek příkaz spustí sám);
- prázdný výstup ani pád hooku (exit 3) akci nezastaví. Proto: když strážce nedá rozhodnutí (pád, prázdný
  nebo vadný výstup), převodník akci zamítne; v Claude Code by v té situaci otevřel okno, tady by akce prošla
  (křížová kontrola Codexem 13. 12. 2026). Vadný vstup od agy (ne JSON) akci nezastaví.
- Relativní cesty agy vztahuje k `cwd` události; hook ale běží v adresáři pluginu, proto strážce běží s cwd
  události a cesta mu jde, jak ji agy poslal (vzory v tajne.txt tak vidí i původní zápis); neexistuje-li cwd,
  převede se na absolutní.
- Strážce se volá s MAREK_HOOK_ALLOW=on: mlčení strážce tu vždy znamená poruchu, ne „bez názoru“.
- `manage_task` s akcí `send_input` posílá text do běžícího procesu (např. shellu): posoudí se jako příkaz.
Přepis session (transcriptPath) má jiný tvar než u Claude, proto se strážci nepředává: okno „bez obsluhy“
se tu nepočítá a riziko se vždy zamítne.
"""
import json, os, subprocess, sys

sys.excepthook = lambda *a: os._exit(0)  # vadný vstup od agy: bez rozhodnutí, výchozí politika agy

AGY_ASK = ("Rizikovou akci zastavil strážce marek-cc-hooks. Jednou větou Markovi popiš, co se zastavilo a proč. "
           "U shellové akce připoj jeden přesný příkaz, který Marek spustí sám v terminálu. "
           "U úpravy souboru uveď přesně, co a kde má změnit. Citlivé údaje nevypisuj. Pojistku neobcházej. Důvod: ")


def cesta(a):
    """Cesta z argumentů agy jako absolutní (relativní k cwd události, ne k adresáři hooku)."""
    p = str(a.get("Path") or "")
    if CWD_OK or not p or os.path.isabs(os.path.expanduser(p)) or not CWD:
        return p
    return os.path.join(CWD, os.path.expanduser(p))


# nástroj Antigravity -> (nástroj Claude Code, převod argumentů)
NASTROJE = {
    "run_command": ("Bash", lambda a: {"command": a.get("CommandLine") or ""}),
    "write_file": ("Write", lambda a: {"file_path": cesta(a)}),
    "edit_file": ("Edit", lambda a: {"file_path": cesta(a)}),
    "read_file": ("Read", lambda a: {"file_path": cesta(a)}),
    "manage_task": ("Bash", lambda a: {"command": str(a.get("Input") or "")}),
}


def vystup(decision, reason="", overwrite=None):
    r = {"decision": decision}
    if reason:
        r["reason"] = reason
    if overwrite:
        r["overwrite"] = overwrite
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0)


d = json.load(sys.stdin)
call = d.get("toolCall") or {}
name, args = call.get("name") or "", call.get("args") or {}
CWD = d.get("cwd") if isinstance(d.get("cwd"), str) else ""
CWD_OK = bool(CWD) and os.path.isdir(CWD)
if name not in NASTROJE or not isinstance(args, dict) or (name == "manage_task" and args.get("Action") != "send_input"):
    sys.exit(0)  # ostatní nástroje strážce nehodnotí: výchozí politika agy
tool, prevod = NASTROJE[name]
ws = d.get("workspacePaths") or []
vstup = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": prevod(args),
         "cwd": d.get("cwd") or "", "session_id": "agy-" + str(d.get("conversationId") or "x")}
env = dict(os.environ, MAREK_HOOK_KLIENT="antigravity", MAREK_HOOK_ALLOW="on",
           CLAUDE_PROJECT_DIR=(ws[0] if ws and isinstance(ws[0], str) else d.get("cwd") or ""))
try:
    p = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pretool-guard.py")],
                       input=json.dumps(vstup), env=env, capture_output=True, text=True, timeout=25,
                       cwd=CWD if CWD_OK else None)
    o = json.loads(p.stdout)["hookSpecificOutput"] if p.returncode == 0 else {}
    rozhodnuti, duvod = o.get("permissionDecision"), str(o.get("permissionDecisionReason") or "")
    novy = o.get("updatedInput", {}).get("command") if name == "run_command" and o.get("updatedInput") else None
    if novy is not None and not isinstance(novy, str):
        rozhodnuti = None  # vadný přepis příkazu = porucha
except Exception:
    rozhodnuti, duvod, novy = None, "", None
if rozhodnuti not in ("allow", "deny", "ask"):
    vystup("deny", AGY_ASK + "strážce akci nedokázal posoudit (příkaz se nepodařilo rozebrat nebo strážce selhal). "
           "Zkus ji zapsat jednodušeji.")
if rozhodnuti == "deny":
    vystup("deny", duvod)
if rozhodnuti == "ask":
    vystup("deny", AGY_ASK + duvod)
vystup("allow", "", {"CommandLine": novy} if novy is not None else None)
