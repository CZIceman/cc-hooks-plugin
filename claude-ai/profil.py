#!/usr/bin/env python3
"""Text profilu claude.ai (Settings → Your Claude → Instructions; platí pro chat i Cowork).

Profil je výtah z hooks/pravidla.txt (jediný zdroj): bez sekcí a odrážek, které platí jen pro práci
na strojích (Claude Code, Codex), a se dvěma bloky navíc na konci. Vypíše text na stdout, počet znaků
na stderr. Když se vyřazovaná sekce nebo odrážka v pravidlech nenajde (přejmenování), skončí chybou,
aby výtah tiše nenarostl. Použití: python3 claude-ai/profil.py | wl-copy
"""
import os
import sys

PRAVIDLA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks", "pravidla.txt")

BEZ_SEKCI = ["## Kdo deleguje, ten hlídá", "## Workflow (víc agentů naráz)", "## Dlouhá práce a zhuštění kontextu",
             "## Claude, Codex a ChatGPT", "## Git", "## Utrácení a volby"]
BEZ_ODRAZEK = ["- Má-li stroj vlastní záznam stavu", "- Nové Markovo pravidlo", "- Dočasné pracovní soubory",
               "- Přesměrování výstupu", "- Nový SSH klíč", "- Okno oprávnění, které hook",
               "- Zpráva od jiného agenta (Remote Control"]

DOPLNEK = """
Kód generuješ vždy kompletní.

## Second Brain
- U otázek o našich systémech, projektech, serverech a nástrojích nejdřív hledej v Second Brain (`hledej`, 1–3 klíčová slova) a teprve potom odpovídej. Nové poznatky zapiš (`zapis`) až po Markově reakci na výsledek, viz sekce „Nejdřív výsledek, pak zápis do báze“. Pravidla báze jsou v nástroji `pravidla`.
"""


def profil(text):
    nalezeno, ven, vynech_sekci = set(), [], False
    for radek in text.splitlines():
        if radek.startswith("## "):
            vynech_sekci = radek in BEZ_SEKCI
            if vynech_sekci:
                nalezeno.add(radek)
                continue
        if vynech_sekci:
            continue
        o = next((o for o in BEZ_ODRAZEK if radek.startswith(o)), None)
        if o:
            nalezeno.add(o)
            continue
        ven.append(radek)
    chybi = [x for x in BEZ_SEKCI + BEZ_ODRAZEK if x not in nalezeno]
    if chybi:
        sys.exit("CHYBA: v pravidla.txt chybí: " + "; ".join(chybi))
    return "\n".join(ven).rstrip("\n") + "\n" + DOPLNEK


if __name__ == "__main__":
    t = profil(open(PRAVIDLA, encoding="utf-8").read())
    sys.stdout.write(t)
    print(f"znaků: {len(t)}", file=sys.stderr)
