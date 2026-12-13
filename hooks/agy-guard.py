#!/usr/bin/env python3
"""Strážce marek-cc-hooks pro Antigravity CLI (agy), od 0.24.0.

Převodník: vstup PreToolUse z Antigravity (toolCall.name, toolCall.args) přeloží do tvaru Claude Code,
zavolá týž strážce pretool-guard.py a jeho rozhodnutí vrátí ve tvaru Antigravity ({"decision", "reason"}).
Pravidla rizika jsou tak jen na jednom místě.

Ověřeno na agy 1.5.30 (13. 12. 2026, testovací plugin):
- `deny` s důvodem akci zastaví a agent důvod vidí („tool call denied by pre-tool hook: …“);
- `ask` v režimu auto (výchozí pro `agy -p`) příkaz spustí bez ptaní, proto se riziko vrací jako `deny`
  s radou jako u Codexu (Marek příkaz spustí sám);
- prázdný výstup ani pád hooku (exit 3) akci nezastaví: chyba převodníku = akce pokračuje (jako u Claude).
Přepis session (transcriptPath) má jiný tvar než u Claude, proto se strážci nepředává: okno „bez obsluhy“
se tu nepočítá a riziko se vždy zamítne.
"""
import json, os, subprocess, sys

sys.excepthook = lambda *a: os._exit(0)  # chyba převodníku: akce pokračuje, výchozí politika agy

AGY_ASK = ("Rizikovou akci zastavil strážce marek-cc-hooks. Jednou větou Markovi popiš, co se zastavilo a proč. "
           "U shellové akce připoj jeden přesný příkaz, který Marek spustí sám v terminálu. "
           "U úpravy souboru uveď přesně, co a kde má změnit. Citlivé údaje nevypisuj. Pojistku neobcházej. Důvod: ")

# nástroj Antigravity -> (nástroj Claude Code, převod argumentů)
NASTROJE = {
    "run_command": ("Bash", lambda a: {"command": a.get("CommandLine") or ""}),
    "write_file": ("Write", lambda a: {"file_path": a.get("Path") or ""}),
    "edit_file": ("Edit", lambda a: {"file_path": a.get("Path") or ""}),
    "read_file": ("Read", lambda a: {"file_path": a.get("Path") or ""}),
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
if name not in NASTROJE or not isinstance(args, dict):
    sys.exit(0)  # ostatní nástroje strážce nehodnotí: výchozí politika agy
tool, prevod = NASTROJE[name]
ws = d.get("workspacePaths") or []
vstup = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": prevod(args),
         "cwd": d.get("cwd") or "", "session_id": "agy-" + str(d.get("conversationId") or "x")}
env = dict(os.environ, MAREK_HOOK_KLIENT="antigravity",
           CLAUDE_PROJECT_DIR=(ws[0] if ws and isinstance(ws[0], str) else d.get("cwd") or ""))
p = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pretool-guard.py")],
                   input=json.dumps(vstup), env=env, capture_output=True, text=True, timeout=25)
o = (json.loads(p.stdout) if p.stdout.strip() else {}).get("hookSpecificOutput") or {}
rozhodnuti, duvod = o.get("permissionDecision"), o.get("permissionDecisionReason") or ""
if rozhodnuti == "deny":
    vystup("deny", duvod)
if rozhodnuti == "ask":
    vystup("deny", AGY_ASK + duvod)
novy = (o.get("updatedInput") or {}).get("command") if tool == "Bash" else None
if rozhodnuti == "allow":
    vystup("allow", "", {"CommandLine": novy} if isinstance(novy, str) else None)
sys.exit(0)
