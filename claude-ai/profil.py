#!/usr/bin/env python3
"""Text profilu claude.ai (Settings → Your Claude → Instructions; platí pro chat i Cowork).

Profil je výtah z hooks/pravidla.txt (jediný zdroj): bez sekcí, odrážek a vět, které platí jen pro práci
na strojích (Claude Code, Codex: shell, subagenti, hooky), a se dvěma bloky navíc na konci. Vypíše text
na stdout, počet znaků na stderr. Každý filtr musí v pravidlech sednout právě jednou, jinak skript skončí
chybou (přejmenování, zdvojení), aby se výtah tiše nezměnil. Použití: python3 claude-ai/profil.py | wl-copy
"""
import os
import sys

PRAVIDLA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks", "pravidla.txt")

BEZ_SEKCI = ["## Agenti", "## Git a tajemství"]
BEZ_ODRAZEK = ["- Dočasné soubory jen ve scratchpadu",                "- Zablokuje-li tě pojistka", "- Po zhuštění přečti", "- Práce delší než hodinu vede `HANDOFF.md`",
               "- Kód vždy zkontroluje"]
# (začátek odrážky, náhrada celé odrážky) – co platí i v chatu, ale bez části pro práci na stroji
NAHRAD_ODRAZKU = [("- Než doporučíš nebo stáhneš AI model",
                   "- Než doporučíš AI model: najdi necenzurovanou verzi, přečti celou kartu a Markovy odkazy, ověř, že ho "
                   "engine na cílové kartě načte, a spočítej, jestli se vejde do paměti a jak bude rychlý."),
                  ("- Nový Markův pokyn",
                   "- Nový Markův pokyn nebo výtku mu napiš jako jednu větu, aby ji Claude Code zapsal do pravidel; "
                   "neukládej ji do paměti Claude.")]
# věty, které v chatu nedávají smysl (shell, hooky, odstraněné sekce)
BEZ_VET = [" Co jde na notebooku, udělej sám (sudo máš).", " Okno oprávnění od hooku je dotaz sám o sobě, předem se textem neptej (mimo agenty).",
           " Vede-li projekt řídící session (je v CLAUDE.md nebo HANDOFF), ptej se jí."]

DOPLNEK = """
Kód generuješ vždy kompletní. Hesla, tokeny a klíče nevypisuj (ani v URL, při výpisu je zamaskuj) a neposílej jiným modelům.

## Second Brain
- U otázek o našich systémech, projektech, serverech a nástrojích nejdřív hledej v Second Brain: jednou za konverzaci `pravidla`, pak `hledej` (1–3 klíčová slova), a teprve potom odpovídej. Nové poznatky zapiš (`zapis`) až po Markově reakci na výsledek, viz sekce „Dokumentace a předání“; před prvním zápisem `pravidla(cast="zapis")`.
"""


def profil(text):
    pocty = {x: 0 for x in BEZ_SEKCI + BEZ_ODRAZEK + [o for o, _ in NAHRAD_ODRAZKU] + BEZ_VET}
    ven, vynech_sekci, vynech_odrazku = [], False, False
    for radek in text.splitlines():
        r = radek.strip()
        if r.startswith("## "):
            vynech_sekci, vynech_odrazku = r in BEZ_SEKCI, False
            if vynech_sekci:
                pocty[r] += 1
        if vynech_sekci:
            continue
        if radek.startswith("- ") or not r:
            vynech_odrazku = False
        elif vynech_odrazku:  # pokračování vyřazené odrážky (vnořený seznam, zalomení)
            continue
        o = next((o for o in BEZ_ODRAZEK if radek.startswith(o)), None)
        if o:
            pocty[o] += 1
            vynech_odrazku = True
            continue
        n = next(((o, t) for o, t in NAHRAD_ODRAZKU if radek.startswith(o)), None)
        if n:
            pocty[n[0]] += 1
            vynech_odrazku = True
            ven.append(n[1])
            continue
        for v in BEZ_VET:
            if v in radek:
                pocty[v] += radek.count(v)
                radek = radek.replace(v, "")
        ven.append(radek)
    spatne = [f"{x!r} ({n}×)" for x, n in pocty.items() if n != 1]
    if spatne:
        sys.exit("CHYBA: filtr v pravidla.txt nesedí právě jednou: " + "; ".join(spatne))
    return "\n".join(ven).rstrip("\n") + "\n" + DOPLNEK


if __name__ == "__main__":
    t = profil(open(PRAVIDLA, encoding="utf-8").read())
    sys.stdout.write(t)
    print(f"znaků: {len(t)}", file=sys.stderr)
