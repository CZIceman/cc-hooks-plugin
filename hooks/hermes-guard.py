#!/usr/bin/env python3
"""Strážce marek-cc-hooks pro Hermes Agent (hook pre_tool_call v config.yaml, `fail_closed: true`).

Převodník: vstup Hermesu přeloží do tvaru Claude Code, zavolá týž pretool-guard.py a „ask“ i „deny“ vrátí
jako {"decision": "block"}; u karet v Hermesu nikdo nesedí, okno by neměl kdo odklepnout. Bezpečná akce = {}.
Když strážce nedá rozhodnutí (pád, vadný výstup), akce se zamítne, stejně jako u agy-guard.py.
"""
import json, os, subprocess, sys

RADA = ("Stopped by Marek's shared safety guard (marek-cc-hooks). Do not work around it. Use a reversible way (your own files, "
        "/tmp/<task>), or if the step is really needed, stop and ask Marek in Czech (on a card: kanban_block kind=needs_input) "
        "and give him one exact command he can run himself. Reason: ")
NASTROJE = {"terminal": "Bash", "write_file": "Write", "patch": "Edit", "read_file": "Read"}


def main():
    d = json.load(sys.stdin)
    a = d.get("tool_input") or {}
    if d.get("tool_name") not in NASTROJE:
        return {}
    cwd = os.environ.get("TERMINAL_CWD") or d.get("cwd") or ""
    if a.get("workdir"):
        cwd = os.path.join(cwd, os.path.expanduser(str(a["workdir"])))
    if d["tool_name"] == "terminal":
        cesty, vstupy = None, [{"command": str(a.get("command") or "")}]
    else:
        cesty = [a["path"]] if a.get("path") else [r.split(":", 1)[1].strip() for r in str(a.get("patch") or "").splitlines()
                                                  if r.startswith(("*** Update File:", "*** Delete File:", "*** Add File:"))]
        vstupy = [{"file_path": os.path.join(cwd, os.path.expanduser(str(c)))} for c in cesty]
    env = dict(os.environ, MAREK_HOOK_KLIENT="antigravity", MAREK_HOOK_ALLOW="on", MAREK_DOHLED="off", CLAUDE_PROJECT_DIR=cwd)
    for vstup in vstupy:
        p = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pretool-guard.py")],
                           input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": NASTROJE[d["tool_name"]], "tool_input": vstup,
                                             "cwd": cwd, "session_id": "hermes-" + str(d.get("session_id") or "x")}),
                           env=env, capture_output=True, text=True, timeout=25, cwd=cwd if os.path.isdir(cwd) else None)
        o = json.loads(p.stdout)["hookSpecificOutput"]
        if o.get("permissionDecision") != "allow":
            return {"decision": "block", "reason": RADA + str(o.get("permissionDecisionReason") or "the guard could not judge it")}
        novy = (o.get("updatedInput") or {}).get("command")      # strážce umí přepsat cp/mv na -n
        if novy and d["tool_name"] == "terminal":
            return {"decision": "modify", "tool_input": {"command": novy}}
    return {}


try:
    print(json.dumps(main(), ensure_ascii=False))
except Exception as e:
    print(json.dumps({"decision": "block", "reason": RADA + f"the guard failed ({type(e).__name__}); write the command more simply"}))
