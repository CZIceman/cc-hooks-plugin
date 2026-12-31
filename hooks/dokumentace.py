#!/usr/bin/env python3
"""Kontrola dokumentace při `git push` (Marek 31. 12. 2026): háček gitu pre-push, git ho spustí těsně před odesláním.

Proč háček gitu, a ne hook Claude Code: agenti zapíšou dokument, uloží a odešlou jedním příkazem (dvě třetiny pushů).
Hook Claude Code by to posuzoval dřív, než se dokument zapíše; git v tu chvíli přesně ví, co odchází.

Stupeň 1, vždy, bez modelu: změnil se kód projektu a žádný jeho dokument .md; odesílaný HANDOFF.md je delší než mez nebo
odkazuje na soubor, který neexistuje → push skončí chybou s návodem. Stupeň 2, velká změna (radku): dokumentaci má předtím
porovnat se změnou jiný agent (Chytrolin 2 přes OpenCode). Zatím se jen zapisuje do ZAZNAM; zastavovat začne po „stupen2“: „stop“.
Po „zastaveni“ zastaveních téhož projektu v jedné session push projde a agent má Markovi napsat, co zůstalo.

Týká se jen Claude Code (proměnná CLAUDECODE); Marek, Hermes, časovače ani Codex se nezastavují. Projekt = nejbližší složka
s HANDOFF.md; pushuje-li agent ze složky projektu, posuzuje se jen ten jeho. Do repa se zapojuje: `dokumentace.py --zapoj <repo>`.
Meze a režim: ~/.config/marek-hooks/dokumentace.json (nepovinné), vypínač MAREK_DOKUMENTACE=off.
Chyba kontroly push nikdy nezastaví."""
import fcntl, glob, json, os, re, subprocess, sys, time

HOME = os.path.expanduser("~")
NASTAVENI = HOME + "/.config/marek-hooks/dokumentace.json"
STAV = HOME + "/.local/state/marek-hooks/dokumentace-pocty.json"
ZAZNAM = HOME + "/.local/state/marek-hooks/dokumentace.jsonl"
VYCHOZI = {"radku": 300, "handoff_radku": 60, "zastaveni": 2, "stupen2": "zapis"}
# Co není kód: dokumenty, data, média. Samotné testy dokument nevyžadují.
NEKOD = re.compile(r"\.(md|txt|json|jsonl|csv|tsv|log|lock|svg|png|jpe?g|webp|gif|pdf|opus|flac|wav|mp3|mp4|stl|step|npz|"
                   r"zip|gz|xz|zst|drawio|xlsx?|docx?|odt)$|(^|/)(tests?|testy|data|vysledky|\.claude)/|(^|/)\.gitignore$|"
                   r"(^|/)package-lock\.json$", re.I)
HACEK = """#!/bin/sh
# Kontrola dokumentace (plugin marek-cc-hooks, hooks/dokumentace.py). Bez pluginu push jen projde.
k="$HOME/cc-hooks-plugin/hooks/dokumentace.py"
[ -f "$k" ] || exit 0
exec python3 "$k" "$@"
"""


def git(*a):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *a], capture_output=True, text=True, timeout=5)
    return r.stdout if r.returncode == 0 else ""


def zmeny(refy):
    """{soubor: změněných řádků} z commitů, které na žádné vzdálené větvi ještě nejsou; a poslední odesílaný commit."""
    z, posledni = {}, None
    for radek in refy:
        c = radek.split()
        if len(c) != 4 or not c[1].strip("0") or not c[2].startswith("refs/heads/"):
            continue  # mazání větve a značky
        mimo = ["^" + c[3]] if c[3].strip("0") and git("cat-file", "-t", c[3]) else []
        posledni = c[1]
        for l in git("log", c[1], *mimo, "--not", "--remotes", "--no-merges", "--no-renames", "--numstat", "--format=").splitlines():
            s = l.split("\t")
            if len(s) == 3:
                z[s[2]] = z.get(s[2], 0) + sum(int(x) for x in s[:2] if x.isdigit())
    return z, posledni


def projekt(repo, soubor):
    d = os.path.dirname(os.path.normpath(os.path.join(repo, soubor)))
    while d == repo or d.startswith(repo + "/"):
        if os.path.isfile(d + "/HANDOFF.md"):
            return d
        d = os.path.dirname(d)
    return None


def chybejici(text, p, repo):
    """Odkazy z HANDOFF.md na soubory projektu, které neexistují. Jen jednoznačné tvary, aby nebyly plané poplachy."""
    ven = []
    for w in re.findall(r"`([^`\s]+)`", text):
        w = re.sub(r"[#:]\d.*$|#.*$", "", w.rstrip(".,;:"))
        if re.search(r"[<>*{}$…|]|\.\.\.", w):
            continue
        if re.match(r"\.\.?/", w) or (w.startswith("docs/") and os.path.isdir(p + "/docs")):
            kde = [os.path.join(p, w), os.path.join(repo, w)]
        elif w.startswith("~/ai-agents/") and not w.endswith("/"):
            kde = [os.path.expanduser(w)]
        else:
            continue
        if not any(os.path.exists(k) for k in kde) and w not in ven:
            ven.append(w)
    return ven


def zkontroloval_jiny(session):
    """Nechala tahle session zkontrolovat dokumentaci jiným agentem? Hledá se v přepisu: agent Claude nebo opencode run."""
    for prepis in glob.glob(f"{HOME}/.claude/projects/*/{session}.jsonl") if session else []:
        with open(prepis, "rb") as h:
            h.seek(max(0, os.path.getsize(prepis) - 20_000_000))
            for l in h:
                if (b'"name":"Agent"' in l or (b'"name":"Bash"' in l and b"opencode run" in l)) \
                        and re.search("kontrol\\w* (nov\\w+ |projektov\\w+ )?dokumentac".encode(), l, re.I):
                    return True
    return False


def nacti(h):
    try:
        d = json.load(h)
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def posud(refy, repo, odkud, session):
    """Vrací (potíže podle projektu, meze). Velkou změnu zapíše do ZAZNAM."""
    meze = dict(VYCHOZI)
    if os.path.exists(NASTAVENI):
        with open(NASTAVENI, encoding="utf-8") as h:
            meze.update(nacti(h))
    z, posledni = zmeny(refy)
    projekty = {}
    for f, n in z.items():
        p = projekt(repo, f)
        if p:
            projekty.setdefault(p, {})[os.path.relpath(os.path.join(repo, f), p)] = n
    muj = projekt(repo, os.path.relpath(odkud, repo) + "/x") if (odkud + "/").startswith(repo + "/") else None
    if muj and muj != repo:  # společné repo: cizí neposlané commity nejsou starost téhle session; z kořene se posoudí všechno
        projekty = {p: s for p, s in projekty.items() if p == muj}
    chyby = {}
    for p, soubory in projekty.items():
        potize = []
        kod = sorted(f for f in soubory if not NEKOD.search(f))
        if kod and not any(f.endswith(".md") for f in soubory):
            potize.append("změnil se kód (" + ", ".join(kod[:3]) + (" a další" if len(kod) > 3 else "") + "), ale žádný dokument projektu")
        if "HANDOFF.md" in soubory:
            text = git("show", f"{posledni}:{os.path.relpath(p, repo)}/HANDOFF.md" if p != repo else f"{posledni}:HANDOFF.md")
            n = len(text.splitlines())
            if n > meze["handoff_radku"]:
                potize.append(f"HANDOFF.md má {n} řádků, nejvýš {meze['handoff_radku']} (historie patří do KRONIKA.md)")
            nejsou = chybejici(text, p, repo)
            if nejsou:
                potize.append("HANDOFF.md odkazuje na neexistující: " + ", ".join(nejsou[:5]))
        velikost = sum(n for f, n in soubory.items() if (f.endswith(".md") and f != "KRONIKA.md") or not NEKOD.search(f))
        if velikost >= meze["radku"]:
            mel = zkontroloval_jiny(session)
            os.makedirs(os.path.dirname(ZAZNAM), exist_ok=True)
            with open(ZAZNAM, "a", encoding="utf-8") as h:
                h.write(json.dumps({"cas": time.strftime("%Y-%m-%d %H:%M"), "projekt": os.path.basename(p), "radku": velikost,
                                    "kontrola": mel, "session": session[:8]}, ensure_ascii=False) + "\n")
            if not mel and meze["stupen2"] == "stop":
                potize.append(f"změna má {velikost} řádků a dokumentaci nezkontroloval jiný agent: pusť na to Chytrolin 2 (opencode run, "
                              "název „Kontrola dokumentace“, skill delegace), ať vrátí jen chybějící a nepravdivé věci")
        if potize:
            chyby[p] = potize
    return chyby, projekty, meze


def main():
    if os.environ.get("CLAUDECODE") != "1" or os.environ.get("MAREK_DOKUMENTACE") == "off":
        return 0
    session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    repo = git("rev-parse", "--show-toplevel").strip()
    chyby, projekty, meze = posud(sys.stdin.read().splitlines(), repo, os.path.normpath(os.path.join(repo, os.environ.get("GIT_PREFIX") or ".")), session)
    os.makedirs(os.path.dirname(STAV), exist_ok=True)
    with open(STAV, "a+", encoding="utf-8") as h:  # bez zápisu počítadla se nezastavuje (výjimka → push projde)
        fcntl.flock(h, fcntl.LOCK_EX)
        h.seek(0)
        ted = time.time()
        pocty = {k: v for k, v in nacti(h).items() if isinstance(v, list) and len(v) == 2 and ted - v[1] < 7200}
        klic = lambda p: session[:8] + " " + p
        zastavit = any(pocty.get(klic(p), [0])[0] < meze["zastaveni"] for p in chyby)
        for p in projekty:
            if p in chyby and zastavit:
                pocty[klic(p)] = [pocty.get(klic(p), [0])[0] + 1, ted]
            else:
                pocty.pop(klic(p), None)
        h.seek(0); h.truncate()
        json.dump(pocty, h)
    if not chyby:
        return 0
    text = "; ".join(f"{os.path.basename(p)}: " + "; ".join(c) for p, c in chyby.items())
    if zastavit:
        print(f"KONTROLA DOKUMENTACE zastavila push. {text}.\nOprav to, ulož a pošli znovu; Marka se na to neptej. Není-li to tvoje "
              "změna, cizí projekt neupravuj a napiš to Markovi.", file=sys.stderr)
        return 1
    print(f"KONTROLA DOKUMENTACE push pustila, i když našla potíže. {text}.\nNapiš Markovi, co zůstalo a proč.", file=sys.stderr)
    return 0


def zapoj(repo):
    spolecna = subprocess.run(["git", "-C", repo, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True, check=True).stdout.strip()
    cil = spolecna + "/hooks/pre-push"
    if os.path.exists(cil) and open(cil, encoding="utf-8").read() != HACEK:
        sys.exit(f"{cil} už existuje a je jiný, nepřepisuji")
    os.makedirs(os.path.dirname(cil), exist_ok=True)
    with open(cil, "w", encoding="utf-8") as h:
        h.write(HACEK)
    os.chmod(cil, 0o755)
    print("zapojeno:", cil)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--zapoj"]:
        for x in sys.argv[2:]:
            zapoj(x)
        sys.exit(0)
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - chyba kontroly push nezastaví
        print(f"Kontrola dokumentace se nepovedla ({type(e).__name__}), push pokračuje.", file=sys.stderr)
        sys.exit(0)
