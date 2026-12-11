"""Kontrola faktů z bloku proti textu stran (priloha_stav).

Použití: python3 kontrola.py strany.json fakty.md
  strany.json  {"1": "text strany 1", "2": "..."}  (z priloha_stav: strany[].strana a strany[].text)
  fakty.md     řádky „- fakt (str. N)“ z opisu bloku
Hlásí: fakt bez čísla strany, strana mimo dokument, číslo, které na citované straně není
(porovnává se po sjednocení mezer, desetinné čárky a pomlček). Návratový kód 1 = blok opakuj
se silnějším modelem.
"""

from __future__ import annotations

import json
import re
import sys

ROZSAH = r"\d+(?:\s*[–-]\s*\d+)?"
STRANA = re.compile(rf"str(?:ana|\.)?\s*({ROZSAH}(?:\s*(?:,|a)\s*{ROZSAH})*)", re.I)  # str. 4, str. 4–7, str. 4, 5 a 9
CISLO = re.compile(r"\d+(?:[.,]\d+)?")


def normalizuj(text: str) -> str:
    text = text.replace(" ", " ").replace("–", "-").replace("—", "-").replace("−", "-")
    text = re.sub(r"(\d),(\d)", r"\1.\2", text)
    return re.sub(r"\s+", "", text)


def zkontroluj(strany: dict[str, str], fakty: str) -> list[str]:
    normal = {int(k): normalizuj(v) for k, v in strany.items()}
    chyby = []
    for cislo_radku, radek in enumerate(fakty.splitlines(), 1):
        r = radek.strip()
        if not r.startswith(("-", "*")) or len(r) < 3:
            continue
        odkazy = STRANA.findall(r)
        if not odkazy:
            chyby.append(f"řádek {cislo_radku}: chybí číslo strany: {r[:80]}")
            continue
        citovane = set()
        posledni = max(normal, default=0)
        for vycet in odkazy:
            for i, (od, do) in enumerate(re.findall(r"(\d+)(?:\s*[–-]\s*(\d+))?", vycet)):
                if i and int(do or od) > posledni:
                    break  # „str. 3, 2019 …“: číslo za čárkou už není strana, výčet končí
                citovane.update(range(int(od), int(do or od) + 1))
        mimo = [s for s in citovane if s not in normal]
        if mimo:
            chyby.append(f"řádek {cislo_radku}: strana {mimo} není mezi dodanými stranami: {r[:80]}")
            continue
        bez_odkazu = STRANA.sub("", r)
        for c in CISLO.findall(bez_odkazu):
            n = normalizuj(c)
            if not any(n in normal[s] for s in citovane):
                chyby.append(f"řádek {cislo_radku}: číslo {c} není na str. {sorted(citovane)}: {r[:80]}")
    return chyby


def main() -> None:
    strany = json.load(open(sys.argv[1], encoding="utf-8"))
    chyby = zkontroluj(strany, open(sys.argv[2], encoding="utf-8").read())
    for c in chyby:
        print(c)
    print(f"{'OK' if not chyby else 'CHYBY'}: {len(chyby)} problémů")
    sys.exit(1 if chyby else 0)


if __name__ == "__main__":
    main()
