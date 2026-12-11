#!/usr/bin/env python3
"""tvrde-tokeny.py — síto proti tichému přepsání faktů při úklidu dokumentace.

Úklid dokumentace přepisuje prózu. Fakta se přitom mají zachovat beze změny —
jenže jestli se to povedlo, dnes kontroluje jen ten, kdo přepisoval, čtením
vlastního diffu. Tenhle skript je mechanická náhrada té disciplíny.

Před úklidem se pořídí snímek „tvrdých tokenů" (čísla, příkazy, cesty, URL,
verze, identifikátory), po úklidu se porovná. Co zmizelo nebo přibylo, se
vypíše k odsouhlasení. Próza se ignoruje záměrně: přeformulovaná věta je
v pořádku, změněné číslo v ní ne.

Použití:
    tvrde-tokeny.py snimek  <cesta>...  --do pred.json
    tvrde-tokeny.py porovnej  pred.json  <cesta>...

Cesta je soubor nebo adresář (adresář se projde rekurzivně, berou se
`*.md` a `*.mdx`; `.git/` a spol. se přeskakují).

Návratový kód: 0 = beze změny · 1 = něco se liší · 2 = chyba použití
(neexistující cesta, snímek bez souboru v porovnávaném rozsahu).

Co síto NEzachytí: změnu na hodnotu, která v souboru už jinde je (porovnávají
se množiny v rámci souboru), znaménko a jednotky u čísla, identifikátory bez
backticků psané malými písmeny. Řádky tabulek a bloků kódu se porovnávají
doslova, takže změna buňky se ukáže.
"""

import argparse
import json
import os
import re
import sys

PRIPONY = (".md", ".mdx")
PRESKOC = {".git", "node_modules", ".venv", "dist", "build", "site-packages",
           "target", "vendor", ".trash", "__pycache__"}

RE_FENCE = re.compile(r"^\s*(?:```|~~~)")
RE_INLINE = re.compile(r"`([^`\n]+)`")
RE_CISLO = re.compile(r"\d+(?:[.,]\d+)*")
RE_VERZE = re.compile(r"\b[vb]\d[\w.\-]*")
RE_CESTA = re.compile(r"(?:~|\.{0,2}/|\b[\w.\-]+/)[\w./{}$@\-]*[\w/}]")
RE_URL = re.compile(r"https?://[^\s)\]\"'>]+")
RE_IDENT = re.compile(r"\b[A-Z][A-Z0-9_]{2,}\b")
RE_TABULKA = re.compile(r"^\s*\|")

KATEGORIE = ("cisla", "prikazy", "tabulky", "kod", "cesty", "url", "verze", "identifikatory")
POPIS = {
    "cisla": "čísla",
    "prikazy": "řádky v blocích kódu",
    "tabulky": "řádky tabulek",
    "kod": "výrazy v backtickách",
    "cesty": "cesty",
    "url": "URL",
    "verze": "verze",
    "identifikatory": "identifikátory (VELKÝMI)",
}


class ChybaPouziti(Exception):
    pass


def soubory(cesty):
    """Rozbal zadané cesty na seznam dokumentů (vždy absolutní cesty).

    Absolutní schválně: snímek pořízený relativní cestou a porovnání
    absolutní by jinak hlásily, že všechny soubory zmizely a jiné přibyly.
    """
    out = []
    for c in cesty:
        c = os.path.abspath(c)
        if not os.path.exists(c):
            raise ChybaPouziti(f"cesta neexistuje: {c}")
        if os.path.isfile(c):
            out.append(c)
            continue
        for koren, adresare, jmena in os.walk(c):
            adresare[:] = [a for a in adresare if a not in PRESKOC]
            for j in sorted(jmena):
                if j.lower().endswith(PRIPONY):
                    out.append(os.path.join(koren, j))
    return sorted(set(out))


def v_rozsahu(cesta, cesty):
    """Leží soubor ze snímku uvnitř právě porovnávaných cest?"""
    for c in cesty:
        c = os.path.abspath(c)
        if cesta == c or cesta.startswith(c.rstrip(os.sep) + os.sep):
            return True
    return False


def tokeny(cesta):
    """Vytáhne ze souboru tvrdé tokeny po kategoriích."""
    nalez = {k: set() for k in KATEGORIE}
    try:
        with open(cesta, encoding="utf-8") as f:
            radky = f.read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        print(f"  ⚠ nelze přečíst {cesta}: {e}", file=sys.stderr)
        return nalez

    v_bloku = False
    for radek in radky:
        if RE_FENCE.match(radek):
            v_bloku = not v_bloku
            continue
        if v_bloku:
            # Celý řádek příkazu je fakt — porovnává se doslova, ne po slovech.
            s = radek.strip()
            if s:
                nalez["prikazy"].add(s)
        elif RE_TABULKA.match(radek):
            # Řádek tabulky je fakt jako příkaz — změna buňky se musí ukázat.
            nalez["tabulky"].add(radek.strip())
        else:
            for m in RE_INLINE.findall(radek):
                nalez["kod"].add(m.strip())

        # Ostatní kategorie se berou z celého souboru včetně bloků kódu:
        # změněné číslo v příkazu je stejná chyba jako změněné číslo ve větě.
        nalez["url"].update(RE_URL.findall(radek))
        bez_url = RE_URL.sub(" ", radek)
        nalez["cesty"].update(
            c for c in RE_CESTA.findall(bez_url) if "/" in c or c.startswith("~"))
        nalez["verze"].update(v.lower() for v in RE_VERZE.findall(radek))
        nalez["identifikatory"].update(RE_IDENT.findall(radek))
        nalez["cisla"].update(RE_CISLO.findall(radek))
    return nalez


def snimek(cesty):
    return {c: {k: sorted(v) for k, v in tokeny(c).items()} for c in soubory(cesty)}


def vypis_mnozinu(nazev, polozky, limit):
    if not polozky:
        return
    ukaz = polozky[:limit]
    print(f"      {nazev}:")
    for p in ukaz:
        print(f"        {p if len(p) <= 120 else p[:117] + '…'}")
    if len(polozky) > limit:
        print(f"        … a {len(polozky) - limit} dalších")


def porovnej(stary, cesty, limit):
    novy = snimek(cesty)
    zmen = 0

    # Snímek, jehož žádný soubor do rozsahu nepatří, je snímek jiného projektu
    # nebo jiných cest — porovnání by jinak prošlo „beze změny".
    if not any(v_rozsahu(s, cesty) for s in stary):
        print("Snímek nepatří k porovnávaným cestám (žádný jeho soubor v nich neleží)"
              " — jiný projekt nebo jiný rozsah?", file=sys.stderr)
        return 2

    # „Zmizel" se hlásí jen u souborů, které do porovnávaného rozsahu vůbec
    # patří. Bez toho zúžení rozsahu (snímek adresáře, porovnání jednoho
    # souboru) vyrobí desítky falešných poplachů a skutečný nález v nich zanikne.
    chybi = sorted(s for s in set(stary) - set(novy) if v_rozsahu(s, cesty))
    mimo = len(set(stary) - set(novy)) - len(chybi)
    nove = sorted(set(novy) - set(stary))
    for s in chybi:
        print(f"\n  ✗ SOUBOR ZMIZEL: {s}")
        zmen += 1
    for s in nove:
        print(f"\n  + soubor přibyl: {s}  (nekontroluje se, ve snímku nebyl)")
    if mimo:
        print(f"\n  … {mimo} souborů ze snímku leží mimo porovnávaný rozsah, přeskočeno.")

    for cesta in sorted(set(stary) & set(novy)):
        radky = []
        for k in KATEGORIE:
            a = set(stary[cesta].get(k, []))
            b = set(novy[cesta].get(k, []))
            zmizelo, pribylo = sorted(a - b), sorted(b - a)
            if zmizelo or pribylo:
                radky.append((k, zmizelo, pribylo))
        if radky:
            zmen += 1
            print(f"\n  ● {cesta}")
            for k, zmizelo, pribylo in radky:
                print(f"    {POPIS[k]}:")
                vypis_mnozinu("zmizelo", zmizelo, limit)
                vypis_mnozinu("přibylo", pribylo, limit)

    print()
    if zmen:
        print(f"ZMĚNA TVRDÝCH ÚDAJŮ v {zmen} souborech — projdi to očima.")
        print("Přeformulovaná věta je v pořádku. Změněné číslo, příkaz nebo cesta ne.")
        return 1
    print(f"Beze změny tvrdých údajů ({len(novy)} souborů).")
    return 0


def main():
    p = argparse.ArgumentParser(add_help=True, description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    pod = p.add_subparsers(dest="prikaz", required=True)

    a = pod.add_parser("snimek", help="ulož stav před úklidem")
    a.add_argument("cesty", nargs="+")
    a.add_argument("--do", required=True, dest="do", help="kam uložit JSON snímek")

    b = pod.add_parser("porovnej", help="porovnej současný stav proti snímku")
    b.add_argument("snimek", help="JSON snímek z příkazu 'snimek'")
    b.add_argument("cesty", nargs="+")
    b.add_argument("--limit", type=int, default=20,
                   help="kolik položek vypsat na kategorii (default 20)")

    args = p.parse_args()
    try:
        return proved(args)
    except ChybaPouziti as e:
        print(f"Chyba: {e}", file=sys.stderr)
        return 2


def proved(args):
    if args.prikaz == "snimek":
        s = snimek(args.cesty)
        if not s:
            print("Nenašel jsem žádný dokument — zkontroluj cesty.", file=sys.stderr)
            return 2
        with open(args.do, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False)
        celkem = sum(len(v) for d in s.values() for v in d.values())
        print(f"Snímek uložen: {len(s)} souborů, {celkem} tvrdých tokenů → {args.do}")
        return 0

    try:
        with open(args.snimek, encoding="utf-8") as f:
            stary = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"Snímek nelze přečíst: {e}", file=sys.stderr)
        return 2
    return porovnej(stary, args.cesty, args.limit)


if __name__ == "__main__":
    sys.exit(main())
