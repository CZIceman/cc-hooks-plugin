"""Odečet tabulky podle polohy (text strany z priloha_stav s rozlozeni=true).

Použití: python3 tabulky.py tabulka.txt [--zahlavi N]
  tabulka.txt  jen řádky tabulky (vystřihni je ze strany), se zachovanými mezerami
  --zahlavi N  kolik řádků nahoře je záhlaví (výchozí: do prvního prázdného řádku)

Dva režimy, vybere se sám:
- široká tabulka: buňky oddělené aspoň dvěma mezerami, sloupce podle záhlaví,
- úzká tabulka (záhlaví na víc řádcích, zalomené popisky): sloupce podle poloh krátkých hodnot
  (X, čísla), řádek tabulky = odstavec mezi prázdnými řádky.
Výstup je tabulka v Markdownu. Buňka s „?“ se nedala přiřadit jednoznačně a je vypsaná pod tabulkou:
ověř ji v originálu. Model tabulku nepřepisuje, jen převezme tento výstup.
"""

from __future__ import annotations

import itertools
import math
import re
import sys

BUNKA = re.compile(r"\S+(?: \S+)*")  # buňky oddělené aspoň dvěma mezerami
SLOVO = re.compile(r"\S+")
MAX_HODNOTA = 6  # krátká hodnota v úzké tabulce (X, 100, 3.5)
PRESAH = 2  # o kolik znaků smí skupinový nadpis přesahovat svůj blok
SPOR = 2  # rozdělení skupin horší o méně než tolik znaků je stejně pravděpodobné
MAX_ROZDELENI = 200_000  # nad tolik možných rozdělení skupin se nezkouší všechna
OKRAJ = 8  # sloupec popisků: slova, která začínají před touto pozicí


def bunky(radek: str) -> list[tuple[int, int, str]]:
    return [(m.start(), m.end(), m.group()) for m in BUNKA.finditer(radek)]


def stred(m: re.Match) -> float:
    return (m.start() + m.end() - 1) / 2


def skupiny(casti: list[tuple[int, int, str]], hlava: list[tuple[int, int, str]]) -> tuple[list[int | None], set[int]]:
    """Rozdělí sloupce na souvislé bloky pod skupinovými nadpisy (sloupce vlevo před první skupinou jsou bez skupiny).

    Blok skupiny musí její nadpis zakrýt (na PRESAH znaků). První skupina začíná co nejpozději, takže
    sloupec s popisky řádků vlevo zůstane bez skupiny. O zbylých hranicích rozhodne, jak blízko je
    nadpis začátku nebo středu bloku. Když je jiné rozdělení skoro stejně dobré, sloupce, na kterých
    se liší, jsou sporné. Když žádné rozdělení nadpisy nezakryje, jsou sporné všechny sloupce ve skupinách.
    """
    K, G = len(hlava), len(casti)
    if G == 0:
        return [None] * K, set()
    if G > K:
        return [None] * K, set(range(K))

    def bloky(zacatky: tuple[int, ...]) -> list[tuple[int, int]]:
        return [(s, (zacatky[g + 1] if g + 1 < G else K) - 1) for g, s in enumerate(zacatky)]

    def zakryva(zacatky: tuple[int, ...]) -> bool:
        return all(hlava[s][0] - PRESAH <= casti[g][0] and casti[g][1] <= hlava[e][1] + PRESAH
                   for g, (s, e) in enumerate(bloky(zacatky)))

    def skore(zacatky: tuple[int, ...]) -> float:
        celkem = 0.0
        for g, (s, e) in enumerate(bloky(zacatky)):
            ba, bb, ga, gb = hlava[s][0], hlava[e][1], casti[g][0], casti[g][1]
            celkem += min(abs(ga - ba), abs((ga + gb) / 2 - (ba + bb) / 2))
        return celkem

    def prirad(zacatky: tuple[int, ...]) -> list[int | None]:
        vysledek: list[int | None] = [None] * K
        for g, (s, e) in enumerate(bloky(zacatky)):
            for k in range(s, e + 1):
                vysledek[k] = g
        return vysledek

    if math.comb(K, G) > MAX_ROZDELENI:
        # příliš mnoho možností: nejbližší skupina podle středu a vše sporné
        stredy_sk = [(a + b) / 2 for a, b, _ in casti]
        vysledek = [min(range(G), key=lambda g: abs(stredy_sk[g] - (a + b) / 2)) for a, b, _ in hlava]
        return vysledek, set(range(K))
    vsechny = list(itertools.combinations(range(K), G))
    platne = [z for z in vsechny if zakryva(z)]
    if not platne:
        z = min(vsechny, key=skore)
        return prirad(z), {k for k, g in enumerate(prirad(z)) if g is not None}
    prvni = max(z[0] for z in platne)
    varianty = sorted((skore(z), z) for z in platne if z[0] == prvni)
    nejlepsi = prirad(varianty[0][1])
    sporne: set[int] = set()
    for sk, z in varianty[1:]:
        if sk - varianty[0][0] >= SPOR:
            break
        sporne.update(k for k, (x, y) in enumerate(zip(nejlepsi, prirad(z))) if x != y)
    return nejlepsi, sporne


def siroka(radky: list[str], zahlavi: int) -> tuple[list[str], list[list[str]], list[str]]:
    # sloupce podle řádku záhlaví s nejvíc buňkami, názvy ze všech řádků záhlaví (záhlaví na víc řádcích)
    vzor = max(range(zahlavi), key=lambda i: len(bunky(radky[i])))
    hlava = bunky(radky[vzor])
    stredy = [(a + b) / 2 for a, b, _ in hlava]
    nazvy = [""] * len(stredy)
    nejiste_skupiny: set[int] = set()
    for i in range(zahlavi):
        casti = bunky(radky[i])
        if i < vzor:
            # skupinový nadpis nad víc sloupci („Vzlet“ nad „Dráha“ a „Přes 15 m“)
            prirazeni, sporne = skupiny(casti, hlava)
            for k, n in enumerate(prirazeni):
                if n is not None:
                    nazvy[k] = (nazvy[k] + " " + casti[n][2]).strip()
            nejiste_skupiny.update(sporne)
            continue
        for a, b, h in casti:
            k = min(range(len(stredy)), key=lambda j: abs(stredy[j] - (a + b) / 2))
            nazvy[k] = (nazvy[k] + " " + h).strip()
    hlava = [(a, b, n) for (a, b, _), n in zip(hlava, nazvy)]
    rozestup = min((b - a for a, b in zip(stredy, stredy[1:])), default=10)
    tolerance = max(3.0, rozestup * 0.3)
    tabulka, nejiste = [], []
    for k in sorted(nejiste_skupiny):
        nejiste.append(f"záhlaví: skupina sloupce {k + 1} („{hlava[k][2]}“) není jednoznačná, ověř v originálu")
    videne: dict[str, int] = {}
    for k, (_, _, n) in enumerate(hlava, 1):
        if n in videne:
            nejiste.append(f"záhlaví: sloupce {videne[n]} a {k} se jmenují stejně („{n}“), ověř skupinu v originálu")
        videne.setdefault(n, k)
    for cislo, radek in enumerate(radky[zahlavi:], zahlavi + 1):
        casti = bunky(radek)
        if not casti:
            continue
        vystup = [""] * len(stredy)
        for a, b, hodnota in casti:
            k = min(range(len(stredy)), key=lambda i: abs(stredy[i] - (a + b) / 2))
            odchylka = abs(stredy[k] - (a + b) / 2)
            if (k > 0 and odchylka > tolerance) or vystup[k]:
                nejiste.append(f"řádek {cislo}: „{hodnota}“ u sloupce „{hlava[k][2]}“, odchylka {odchylka:.0f} znaků")
                hodnota += " ?"
            vystup[k] = (vystup[k] + " " + hodnota).strip()
        tabulka.append(vystup)
    return [h for _, _, h in hlava], tabulka, nejiste


def uzka(radky: list[str], zahlavi: int) -> tuple[list[str], list[list[str]], list[str]]:
    telo = radky[zahlavi:]
    body = sorted(stred(m) for r in telo for m in SLOVO.finditer(r)
                  if len(m.group()) <= MAX_HODNOTA and m.start() >= OKRAJ)
    shluky: list[list[float]] = []
    for x in body:
        if shluky and x - shluky[-1][-1] <= 2.5:
            shluky[-1].append(x)
        else:
            shluky.append([x])
    sloupce = [sum(s) / len(s) for s in shluky if len(s) >= 2]
    if len(sloupce) < 2:
        raise SystemExit("Nenašel jsem aspoň dva sloupce hodnot. Tabulku ověř v originálu.")
    tolerance = max(2.0, min(b - a for a, b in zip(sloupce, sloupce[1:])) * 0.4)

    def k_sloupci(x: float) -> tuple[int, float]:
        i = min(range(len(sloupce)), key=lambda j: abs(sloupce[j] - x))
        return i, abs(sloupce[i] - x)

    zona = min(sloupce) - tolerance - 1  # co začíná před první hodnotou, je popisek

    def hodnoty(r: str) -> list[re.Match]:
        return [m for m in SLOVO.finditer(r) if m.start() >= zona]

    def hodnotovy(r: str) -> bool:
        h = hodnoty(r)
        return bool(h) and all(len(m.group()) <= MAX_HODNOTA and k_sloupci(stred(m))[1] <= tolerance for m in h)

    def popisek_radku(r: str) -> str:
        return r[:int(zona)].strip() if hodnotovy(r) else r.strip()

    nejiste = []
    hlavicky = [""] * len(sloupce)
    popisek_hlavy = []
    for r in radky[:zahlavi]:
        pouzite = set()
        for m in SLOVO.finditer(r):
            if m.start() < OKRAJ or len(m.group()) > MAX_HODNOTA:
                popisek_hlavy.append(m.group())
                continue
            k, odchylka = k_sloupci(stred(m))
            if k in pouzite or odchylka > tolerance:
                nejiste.append(f"záhlaví: „{m.group()}“ nejde jednoznačně přiřadit ke sloupci")
                hlavicky[k] += " ?"
            pouzite.add(k)
            hlavicky[k] = (hlavicky[k] + " " + m.group()).strip()

    odstavce, aktualni = [], []
    for i, r in enumerate(telo, zahlavi + 1):
        if r.strip():
            aktualni.append((i, r))
        elif aktualni:
            odstavce.append(aktualni)
            aktualni = []
    if aktualni:
        odstavce.append(aktualni)

    tabulka = []
    for od in odstavce:
        hodnotove = [(i, r) for i, r in od if hodnotovy(r)]
        popisek = " ".join(p for p in (popisek_radku(r) for _, r in od) if p)
        if len(hodnotove) != 1:
            nejiste.append(f"řádky {od[0][0]}–{od[-1][0]}: {len(hodnotove)} řádků s hodnotami u popisku „{popisek}“")
        vystup = [""] * len(sloupce)
        for _, r in hodnotove:
            for m in hodnoty(r):
                k, _ = k_sloupci(stred(m))
                hodnota = m.group()
                if vystup[k]:
                    hodnota += " ?"
                    nejiste.append(f"„{popisek}“: dvě hodnoty ve sloupci „{hlavicky[k]}“")
                vystup[k] = (vystup[k] + " " + hodnota).strip()
        tabulka.append([popisek or "?"] + vystup)
    return [" ".join(popisek_hlavy) or "Položka"] + hlavicky, tabulka, nejiste


def odecti(text: str, zahlavi: int | None = None) -> tuple[list[str], list[list[str]], list[str]]:
    radky = text.rstrip("\n").splitlines()
    while radky and not radky[0].strip():
        radky.pop(0)
    if zahlavi is None:
        zahlavi = 1 if len(bunky(radky[0])) >= 3 else next((i for i, r in enumerate(radky) if not r.strip()), 1)
    if max(len(bunky(r)) for r in radky[:zahlavi]) >= 3:
        return siroka(radky, zahlavi)
    return uzka(radky, zahlavi)


def main() -> None:
    args = sys.argv[1:]
    zahlavi = None
    if "--zahlavi" in args:
        i = args.index("--zahlavi")
        zahlavi = int(args[i + 1])
        del args[i:i + 2]
    text = open(args[0], encoding="utf-8").read() if args else sys.stdin.read()
    hlava, tabulka, nejiste = odecti(text, zahlavi)
    print("| " + " | ".join(hlava) + " |")
    print("|" + "---|" * len(hlava))
    for r in tabulka:
        print("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |")
    if nejiste:
        print("\nNejisté buňky (ověř v originálu):")
        for n in nejiste:
            print("- " + n)


if __name__ == "__main__":
    main()
