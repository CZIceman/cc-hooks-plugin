#!/usr/bin/env python3
"""Hlídá, aby pravidla nebobtnala (0.28.0). Od 1. 10. do 31. 12. 2026 narostla z 1 760 na 22 398 znaků.
Strop není cíl: nové pravidlo se vejde tak, že nahradí nebo zkrátí jiné."""
import os, re, subprocess, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
STROP = 9000
t = open(os.path.join(R, "hooks", "pravidla.txt"), encoding="utf-8").read()
bad = 0
def chk(jmeno, ok, info=""):
    global bad; bad += not ok; print("OK  " if ok else "CHYBA", jmeno, info)
chk(f"nejvýš {STROP} znaků", len(t) <= STROP, len(t))
chk("bez dějin (Marek + datum patří do README)", not re.search(r"Marek \d+\. (a \d+\. )?\d+\. 20\d\d", t))
o = [x for x in t.splitlines() if x.startswith("- ")]
chk("žádná odrážka dvakrát", len(o) == len(set(o)))
for s in re.findall(r"skill(?:em|u)? `([\w-]+)`", t):
    chk(f"skill {s} existuje", any(os.path.exists(os.path.join(R, a, s, "SKILL.md")) for a in ("skills", "skilly")))
p = subprocess.run([sys.executable, os.path.join(R, "claude-ai", "profil.py")], capture_output=True, text=True)
chk("výtah pro claude.ai jde vytvořit", p.returncode == 0, p.stderr.strip()[:200])
print("pravidla: selhalo", bad); sys.exit(1 if bad else 0)
