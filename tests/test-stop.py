#!/usr/bin/env python3
"""Test Stop hooku na syntetických přepisech a na skutečném přepisu (jen čtení)."""
import json, os, subprocess, sys, tempfile
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")
def tr(items):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    for i in items: f.write(json.dumps(i) + "\n")
    f.close(); return f.name
U = lambda t: {"type": "user", "message": {"role": "user", "content": t}}
A = lambda *b: {"type": "assistant", "message": {"role": "assistant", "content": list(b)}}
TXT = lambda t: {"type": "text", "text": t}
TU = lambda n, i: {"type": "tool_use", "id": "t", "name": n, "input": i}
def run(items, final, **kw):
    r = subprocess.run([sys.executable, os.path.join(D, "stop-guard.py")], capture_output=True, text=True,
        input=json.dumps({"transcript_path": tr(items), "last_assistant_message": final, **kw}), env={**os.environ, **kw.pop("env", {})})
    o = r.stdout.strip()
    return r.returncode, ("-" if not o else ("block" if '"block"' in o else "ctx")), o
cases = [
 ("slovo hotovo samo upozornění nevyvolá (0.28.0)", [U("oprav"), A(TXT("Je to hotovo."))], "Je to hotovo.", "-"),
 ("hotovo s Bash", [U("oprav"), A(TU("Bash", {"command": "pytest"}), TXT("Hotovo"))], "Hotovo, testy prošly.", "-"),
 # od 0.10.0: upozornění jen na commit bez dokumentace projektu; zápis do báze dokumentaci nenahrazuje
 ("změna bez commitu", [U("x"), A(TU("Bash", {"command": "sudo dnf install -y htop"}), TXT("Nainstalováno."))], "Nainstalováno.", "-"),
 ("commit bez dokumentace", [U("x"), A(TU("Bash", {"command": "git add a.py && git commit -m x"}), TXT("Commit proveden."))], "Commit proveden.", "ctx"),
 ("git -C commit bez dokumentace", [U("x"), A(TU("Bash", {"command": "git -C /srv/x commit -am x"}), TXT("Commit proveden."))], "Commit proveden.", "ctx"),
 ("commit + zápis do báze", [U("x"), A(TU("Bash", {"command": "git commit -am x"}), TU("mcp__claude_ai_Marek_Second_Brain__zapis", {}), TXT("Ok"))], "Ok", "ctx"),
 ("commit s README v příkazu", [U("x"), A(TU("Bash", {"command": "git add a.py README.md && git commit -m x"}), TXT("Ok"))], "Ok", "-"),
 ("commit + Edit HANDOFF", [U("x"), A(TU("Edit", {"file_path": "/p/HANDOFF.md"}), TU("Bash", {"command": "git commit -am x"}), TXT("Ok"))], "Ok", "-"),
 ("git log není commit", [U("x"), A(TU("Bash", {"command": "git log --oneline | head"}), TXT("Vidím 3 commity."))], "Vidím 3 commity.", "-"),
 ("jen čtení", [U("x"), A(TU("Bash", {"command": "ls -la"}), TXT("Vidím 3 soubory."))], "Vidím 3 soubory.", "-"),
 ("starý tah se nepočítá", [U("a"), A(TU("Bash", {"command": "rm x"})), U("b"), A(TXT("Odpověď bez změn."))], "Odpověď bez změn.", "-"),
]
bad = 0
for n, items, fin, exp in cases:
    rc, dec, _ = run(items, fin); ok = rc == 0 and dec == exp; bad += not ok
    print("OK  " if ok else "CHYBA", f"{n:28} -> {dec:5} (čekáno {exp})")
rc, dec, _ = run(cases[0][1], "hotovo", stop_hook_active=True); ok = dec == "-"; bad += not ok
print("OK  " if ok else "CHYBA", f"{'stop_hook_active mlčí':28} -> {dec}")
r = subprocess.run([sys.executable, os.path.join(D, "stop-guard.py")], input="{špatně", capture_output=True, text=True)
ok = r.returncode == 0 and not r.stdout; bad += not ok
print("OK  " if ok else "CHYBA", "rozbitý vstup = nic, rc", r.returncode)
# od 0.8.0 otázka na konci tahu neblokuje (kdy se ptát, určují pravidla)
Q = lambda fin, *extra: [U("x"), A(*extra, TXT(fin))]
qcases = [
 ("otázka na konci neblokuje", Q("Návrh je připraven. Mám pokračovat?"), "Návrh je připraven. Mám pokračovat?", {}, "-"),
 ("otázka v markdownu neblokuje", Q("Použít A?"), "Použít A, nebo B? **Mám pokračovat?**", {}, "-"),
 ("otázka uprostřed, konec bez ? ", Q("x"), "Měl jsem se zeptat, jestli A? Rozhodl jsem sám a použil A.", {}, "-"),
 ("otázka + AskUserQuestion v tahu", Q("x", TU("AskUserQuestion", {})), "Který model?", {}, "-"),
 ("otázka na mazání projde", Q("x"), "Smazat starou zálohu?", {}, "-"),
 ("otázka na heslo projde", Q("x"), "Vložit heslo do konfigurace?", {}, "-"),
 ("otázka u dílny projde", Q("x"), "Zadat úkol do dílny?", {}, "-"),
 ("stop_hook_active + otázka mlčí", Q("x"), "Mám pokračovat?", {"stop_hook_active": True}, "-"),
]
for n, items, fin, kw, exp in qcases:
    rc, dec, _ = run(items, fin, **kw); ok = rc == 0 and dec == exp; bad += not ok
    print("OK  " if ok else "CHYBA", f"{n:32} -> {dec:5} (čekáno {exp})")
# dohled nad delegací (podrobně tests/test-dohled.py): od 0.20.0 blokuje jen zadání jiné session bez budíku
RES = lambda tid, tur: {"type": "user", "message": {"role": "user", "content": [{"tool_use_id": tid, "type": "tool_result", "content": "ok"}]}, "toolUseResult": tur}
BG = [A(TU("Agent", {"description": "Výpočet", "prompt": "HOTOVO: x PŘI CHYBĚ: y", "run_in_background": True}) | {"id": "toolu_1"}),
      RES("toolu_1", {"isAsync": True, "status": "async_launched", "agentId": "a1"})]
NOTE = {"type": "user", "message": {"role": "user", "content": "<task-notification>\n<task-id>a1</task-id>\n<tool-use-id>toolu_1</tool-use-id>\n<status>completed</status>\n<summary>x</summary>\n</task-notification>"}}
CRON = [A(TU("CronCreate", {"cron": "*/10 * * * *", "prompt": "p", "recurring": True}) | {"id": "toolu_2"}),
        RES("toolu_2", {"id": "c1", "recurring": True, "durable": False, "nextFireAt": 1})]
MSG = [A(TU("SendMessage", {"to": "bridge:session_X", "message": "HOTOVO: x PŘI CHYBĚ: y"}) | {"id": "toolu_3"}),
       RES("toolu_3", {"success": True})]
dcases = [
 ("dohled: subagent na pozadí bez budíku (hlídá Claude Code)", [U("x")] + BG, "-"),
 ("dohled: zadání jiné session bez budíku", [U("x")] + MSG, "block"),
 ("dohled: s budíkem", [U("x")] + MSG + CRON, "-"),
 ("dohled: po task-notification completed", [U("x")] + BG + [NOTE], "-"),
]
for n, items, exp in dcases:
    rc, dec, _ = run(items, "Zadáno."); ok = rc == 0 and dec == exp; bad += not ok
    print("OK  " if ok else "CHYBA", f"{n:56} -> {dec:5} (čekáno {exp})")
rc, dec, o = run([U("x"), A(TU("Bash", {"command": "git commit -m x"}), TXT("Uloženo."))], "Uloženo.", env={"MAREK_STOP_MODE": "block"})
bad += rc != 0 or dec != "block"
print("režim block ->", dec)
print("stop: selhalo", bad)
sys.exit(1 if bad else 0)
