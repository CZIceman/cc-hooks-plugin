#!/usr/bin/env python3
"""Test háčku gitu pre-push (hooks/dokumentace.py) skutečným `git push` v dočasných repech."""
import json, os, shutil, subprocess, sys, tempfile
KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.realpath(tempfile.mkdtemp(prefix="dok-")); H = T + "/home"; os.makedirs(H)
os.symlink(KOREN, H + "/cc-hooks-plugin")
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "MAREK_", "GIT_"))}
ENV |= {"HOME": H, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t", "PYTHONDONTWRITEBYTECODE": "1"}
celkem = selhalo = n = 0


def sh(c, cwd, sid=None, **env):
    """Bez sid jako Marek v terminálu, se sid jako Claude Code."""
    e = {**ENV, **({"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": sid} if sid else {}), **env}
    r = subprocess.run(["bash", "-c", c], cwd=cwd, env=e, capture_output=True, text=True)
    return r.returncode, r.stderr
def zapis(f, s):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w") as h: h.write(s)
def chk(popis, r, prosel, obsahuje="", neobsahuje="\0"):
    global celkem, selhalo
    celkem += 1
    if (r[0] == 0) != prosel or obsahuje not in r[1] or neobsahuje in r[1]:
        selhalo += 1; print("CHYBA", popis, "| čekáno", "projde" if prosel else "zastaví", repr(obsahuje), "| je", r)
def repo():
    global n
    n += 1; r = f"{T}/r{n}"; sh(f"git init -q --bare -b master o{n}.git && git clone -q o{n}.git r{n}", T)
    for p in "ab":
        zapis(f"{r}/{p}/HANDOFF.md", "# stav\n"); zapis(f"{r}/{p}/kod.py", "x = 1\n"); zapis(f"{r}/{p}/docs/A.md", "a\n")
    sh(f"git checkout -qb master; git add -A && git commit -qm z && git push -q -u origin master && python3 {KOREN}/hooks/dokumentace.py --zapoj .", r)
    return r


P = "git push -q origin master"; Z = "KONTROLA DOKUMENTACE zastavila"; OK = ("", "KONTROLA")
r = repo(); zapis(r + "/a/kod.py", "x = 2\n"); sh("git commit -qam k", r)
chk("kód bez dokumentu", sh(P, r + "/a", "s1"), False, "a: změnil se kód (kod.py), ale žádný dokument")
chk("podruhé", sh(P, r + "/a", "s1"), False, Z)
chk("jiná session má vlastní počítadlo", sh(P, r + "/a", "s2"), False, Z)
chk("potřetí projde s hlášením", sh(P, r + "/a", "s1"), True, "Napiš Markovi")
zapis(r + "/a/kod.py", "x = 3\n")
chk("dokument zapsaný stejným příkazem", sh(f"cat >> HANDOFF.md <<'E'\nnový stav\nE\ngit add kod.py HANDOFF.md && git commit -qm x && {P}", r + "/a", "s3"), True, *OK)
chk("dlouhý HANDOFF stejným příkazem", sh(f"seq 70 > HANDOFF.md && git commit -qam x && {P}", r + "/a", "s4"), False, "70 řádků")
chk("oprava projde", sh(f"echo ok > HANDOFF.md && git commit -qam x && {P}", r + "/a", "s4"), True, *OK)

r = repo(); zapis(r + "/a/kod.py", "x = 2\n"); zapis(r + "/b/cizi.py", "rozdělané\n"); zapis(r + "/a/HANDOFF.md", "nový\n")
chk("cizí nesledovaný soubor při commit -am", sh(f"git commit -qam x && {P}", r, "c1"), True, *OK)
zapis(r + "/b/kod.py", "cizí\n"); sh("git commit -qm cizi -- b/kod.py", r); zapis(r + "/a/HANDOFF.md", "další\n")
chk("cizí neposlaný commit, push ze složky projektu", sh(f"git commit -qm x -- HANDOFF.md && {P}", r + "/a", "c2"), True, *OK)
zapis(r + "/b/kod.py", "cizí 2\n"); sh("git commit -qm cizi -- b/kod.py", r)
chk("push z kořene posoudí všechno a cizí nenechá upravit", sh(P, r, "c3"), False, "cizí projekt neupravuj")
chk("Marek v terminálu", sh(P, r), True, *OK)

r = repo(); zapis(r + "/HANDOFF.md", "# kořen\n"); sh(f"git add -A && git commit -qm k && {P}", r); zapis(r + "/a/kod.py", "x = 7\n"); sh("git commit -qam k", r)
chk("push z kořene, který má vlastní HANDOFF.md, posoudí i projekty", sh(P, r, "k1"), False, "a: změnil se kód")
r = repo(); sh("git tag v1 && git branch stara && git push -q origin stara", r); zapis(r + "/a/kod.py", "x = 9\n"); sh("git commit -qam k", r)
chk("značka", sh("git push -q origin v1", r, "r1"), True, *OK)
chk("mazání větve", sh("git push -q origin :stara", r, "r1"), True, *OK)
chk("poslání staršího commitu", sh("git push -q origin origin/master:refs/heads/jina", r, "r1"), True, *OK)
chk("nová větev s kódem", sh("git switch -qc nova && git push -q -u origin nova", r, "r2"), False, Z)
chk("merge do master posoudí nové commity", sh(f"git switch -q master && git merge -q nova; {P}", r, "r3"), False, Z)
sh(f"git worktree add -q {r}-wt -b wt && echo dok > {r}-wt/a/HANDOFF.md && git -C {r}-wt commit -qam d", r)
chk("worktree používá stejný háček a s dokumentem projde", sh("git push -q origin HEAD:master", r + "-wt/a", "w1"), True, *OK)

r = repo(); zapis(r + "/a/HANDOFF.md", "`docs/A.md` `docs/NENI.md` `../b/kod.py` `docs/<x>.md` `docs/*.md` `KRONIKA.md` `/srv/x` `docs/A.md:12`\n"); sh("git commit -qam h", r)
chk("neexistující odkaz", sh(P, r, "h1"), False, "neexistující: docs/NENI.md.")
shutil.rmtree(r + "/a/docs"); zapis(r + "/a/HANDOFF.md", "`docs/CIZI.md`\n"); sh("git add -A && git commit -qm h", r)
chk("projekt bez docs/: cizí docs/ se nehlásí", sh(P, r, "h2"), True, *OK)
zapis(r + "/a/tests/t.py", "t\n"); zapis(r + "/a/data/d.json", "{}\n"); sh("git add -A && git commit -qm t", r)
chk("jen testy a data", sh(P, r, "h3"), True, *OK)
zapis(r + "/koren.py", "1\n"); sh("git add -A && git commit -qm t", r)
chk("soubor mimo projekty", sh(P, r, "h4"), True, *OK)

r = repo(); zapis(r + "/a/kod.py", "x\n" * 300); zapis(r + "/a/docs/A.md", "c\n"); sh("git commit -qam v", r); sh("git branch v2 && git branch v3 && git branch v4 && git branch v5", r)
chk("velká změna se zatím jen zapíše", sh("git push -q origin v2", r, "v1"), True, *OK)
with open(H + "/.local/state/marek-hooks/dokumentace.jsonl") as h: z = json.loads(h.read().splitlines()[-1])
chk("záznam", (0 if z["projekt"] == "a" and z["radku"] >= 300 and z["kontrola"] is False and z["session"] == "v1" else 1, str(z)), True)
zapis(H + "/.config/marek-hooks/dokumentace.json", '{"stupen2": "stop"}')
r = repo(); zapis(r + "/a/kod.py", "x\n" * 300); zapis(r + "/a/docs/A.md", "c\n"); sh("git commit -qam v", r)
chk("velká změna v režimu stop", sh(P, r, "v3"), False, "Chytrolin 2")
PR = H + "/.claude/projects/p/"
zapis(PR + "v4.jsonl", '{"message":{"content":[{"type":"tool_use","name":"Agent","input":{"description":"Rešerše","prompt":"kontrola kódu"}}]}}\n')
chk("jiný agent nestačí", sh(P, r, "v4"), False, Z)
zapis(PR + "v5.jsonl", '{"message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"opencode run --title \\"Kontrola dokumentace\\" -m x"}}]}}\n')
chk("kontrola přes OpenCode stačí", sh(P, r, "v5"), True, *OK)
zapis(H + "/.config/marek-hooks/dokumentace.json", "rozbité")
zapis(r + "/a/kod.py", "y\n"); sh("git commit -qam k", r)
chk("rozbité nastavení = výchozí meze", sh(P, r, "x1"), False, Z)
zapis(H + "/.local/state/marek-hooks/dokumentace-pocty.json", "[]")
chk("poškozené počítadlo", sh(P, r, "x2"), False, Z)
chk("vypínač", sh(P, r, "x3", MAREK_DOKUMENTACE="off"), True, *OK)
zapis(r + "/a/kod.py", "z\n"); sh("git commit -qam k", r); os.remove(H + "/.local/state/marek-hooks/dokumentace-pocty.json"); os.makedirs(H + "/.local/state/marek-hooks/dokumentace-pocty.json")
chk("nezapisovatelné počítadlo push nezastaví", sh(P, r, "x4"), True, "se nepovedla")
os.remove(H + "/cc-hooks-plugin"); zapis(r + "/a/kod.py", "q\n"); sh("git commit -qam k", r)
chk("bez pluginu push projde", sh(P, r, "x5"), True, *OK)
os.symlink(KOREN, H + "/cc-hooks-plugin"); zapis(r + "/.git/hooks/pre-push", "#!/bin/sh\n# vlastní\n")
chk("cizí háček se nepřepíše", sh(f"python3 {KOREN}/hooks/dokumentace.py --zapoj .", r), False, "už existuje")
shutil.rmtree(T)
print(f"dokumentace: selhalo {selhalo} z {celkem}")
sys.exit(bool(selhalo))
