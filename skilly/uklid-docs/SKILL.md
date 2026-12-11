---
name: uklid-docs
description: Generální úklid dokumentace projektu. Pročistí všechny dokumenty od zastaralých informací, zarovná je na aktuální stav podle gitu a kódu, zkontroluje, že se neztratila čísla, příkazy ani cesty, a commitne. Je to drahé (minuty), proto jen jednou za čas, třeba na konci fáze nebo když /handoff hlásí zaostalé dokumenty. Předání session řeší /handoff. Spouští jen uživatel příkazem /uklid-docs.
disable-model-invocation: true
---

# /uklid-docs — generální úklid dokumentace

Funguje v libovolném projektu, cesty zjišťuj dynamicky. Piš jazykem projektu. Pořadí kroků je závazné.
Každé selhání řekni nahlas: kontrola, která nic nenašla proto, že nemohla, je horší než žádná.
Hledání v textu dělej přes `command grep` (v nástroji Bash je `grep` přesměrovaný na ugrep,
který tiše přeskakuje soubory z `.gitignore`). **Proměnné shellu mezi voláními nepřežijí.** Každý blok je soběstačný a začíná
`cd "<kořen projektu potvrzený v 0a>" || exit 1`. Rozsah je všude týž: `.` v tomhle kořeni
(hledání, snímek, porovnání i commit).

## Krok 0 — Ověření před první změnou (když cokoli nevyjde, úklid nezačínej)

**0a. Projekt.** Spusť v adresáři projektu a výsledek nech uživatele potvrdit:

```bash
echo "projekt: $PWD  repo: $(git rev-parse --show-toplevel 2>/dev/null || echo '(není git repo)')  remote: $( (git remote get-url origin 2>/dev/null || echo '-') | sed -E 's#://[^/@]+@#://***@#')"
```

Potvrzený adresář je **kořen projektu** pro celý úklid (může být podsložkou repa, pak se commituje
jen ona). **Není-li to git repo, úklid nespouštěj:** bez gitu není návrat ani přehled změn. Nabídni
`git init` + první commit (jen lokálně, nic se neposílá) a pokračuj až po souhlasu.

**0b. Jsi na repu sám?** `git add -A -- .` sebere i cizí necommitnuté změny. Může-li na repu pracovat
jiná relace, člověk nebo synchronizace, ověř to, nebo se zeptej (pravidla souběhu mají přednost).

**0c. Návratový bod.** Nejdřív se podívej, co by se commitlo:

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
git status --short -- .
```

Jsou-li mezi tím nesledované soubory (`??`) nebo cokoli, co vypadá jako klíč, token, heslo nebo `.env`,
**ZASTAV** a nech si seznam potvrdit (snapshot by je commitnul). Pak:

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
PRED=$(git rev-parse HEAD)
git add -A -- . && git commit -q -m "uklid-docs: snapshot před úklidem dokumentace" -- .
echo "PRED=$PRED PO=$(git rev-parse HEAD)"; echo "ZBYLO:"; git status --short -- .
```

Nikdy `git add -A` ani `git commit` bez `-- .` (bez něj by commit sebral i to, co je v indexu mimo kořen). Rozhoduje stav stromu, ne návratový kód (commit končí chybou i tehdy,
když nebylo co commitnout). Nikdy neuváděj hash, o kterém nevíš, že odpovídá snapshotu:

| ZBYLO | PRED vs PO | rollback bod |
|---|---|---|
| nic | liší se | `PO` (snapshot vznikl) |
| nic | stejné | stávající HEAD; nepiš „snapshot vytvořen" |
| něco | jakkoli | **STOP**, vypiš, co zůstalo; úklid nezačínej |

## Krok 1 — Skutečný stav

Aktuální stav skládej z kódu, konfigurace a těl commitů, ne z paměti ani ze staré prózy
(snapshot commit z 0c ignoruj). Posledních 30 commitů v rozsahu slouží jako mapa změn:

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
git log --format='%h %ad %an: %s%n%b' --date=short -30 -- .
git status --short -- .
```

`git status --short` vypisuje cesty relativně ke kořeni projektu, stejně jako `git diff --relative`.
Tytéž cesty pak používej v `git checkout` a `git diff`.

Z konverzace doplň, co je rozdělané, co se zkusilo a nevyšlo. Každé tvrzení nese značku:

| Značka | Znamená | Příklad |
|---|---|---|
| **[T]** | sám jsi spustil a viděl výsledek | `curl /mcp` bez tokenu vrátil 401 |
| **[K]** | vyčteno z kódu nebo konfigurace | unit má `Restart=always` (nikdo nerebootoval) |
| **[D]** | tvrdí to dokumentace, neověřeno | README píše, že umí SVG |
| **[O]** | odhad | pod Dockerem to nejspíš poběží |

[K] není [T]. Neověřené označ jako neověřené, i když si jsi jistý. Značku nezvyšuj bez nového důkazu.

## Krok 2 — Najdi dokumentaci a pořiď snímek

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
find . -type f \( -iname "*.md" -o -iname "*.mdx" \) \
  -not -path "*/.git/*" -not -path "*/node_modules/*" -not -path "*/vendor/*" \
  -not -path "*/dist/*" -not -path "*/build/*" -not -path "*/.venv/*" \
  -not -path "*/site-packages/*" -not -path "*/target/*" -not -path "*/.trash/*" \
  -not -path "*/__pycache__/*" -print0 | xargs -0 -r wc -l | sort -rn
```

Hloubku neomezuj; další cizí nebo generované stromy vyluč a řekni to. Seznam s počty řádků
vypiš dřív, než začneš číst. Nevejde-li se to do kontextu, řekni to a domluv rozsah; nepředstírej,
že jsi četl vše. Před prvním přepsáním (`<složka skillu>` = složka tohoto skillu, v Claude Code `${CLAUDE_SKILL_DIR}`;
skript spouštěj přes `python3`, příznak spustitelnosti se při rozvozu ztrácí):

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
python3 "<složka skillu>/tvrde-tokeny.py" snimek . --do "$(git rev-parse --absolute-git-dir)/uklid-docs-snimek.json"
```

**Neprořezávej** dokumenty, jejichž hodnotou je historie nebo přesné znění (podle obsahu, ne jména):
append-only vlákna a changelogy, datované protokoly, vědomě drženou historii a referenční data
(tabulky hodnot, gold reference, vzorky — ani diakritiku, ani formát). **Instrukční soubory**
(CLAUDE.md, AGENTS.md, pravidla pro agenty): pravidla neslučuj ani nemaž, oprav jen zjevně
neplatná fakta a každou změnu pravidla dej uživateli k potvrzení. Nejsi-li si jistý, zeptej se.

## Krok 3 — Pročisti a zarovnej

- Zastaralé smaž; přepisuj odstavce (REPLACE), nepřidávej vedle (APPEND). Žádná historie v živých docs („dříve X", „kolo 3"); ta je v gitu.
- Každý fakt na jednom místě, jinde odkaz; dokumenty se stejnou rolí sluč. Interní docs mají po úklidu být kratší.
- Aktuální pravdu (čísla, verze, co běží, kontrakty) sjednoť všude podle gitu a kódu, ne podle staré prózy.
- Názvy, ID, klíče, příkazy a čísla zachovej přesně; měň jen prózu, popisně, bez hutného bezpečnostního žargonu.

**`README.md` je výjimka: píše se pro člověka, podrobně**, aby z něj nezasvěcený pochopil, co
aplikace dělá a jak se ovládá: účel a doména, místo v celku a tok dat, slovníček, typický průběh
práce, funkce a příkazy s příklady, architektura a kontrakty, instalace, konfigurace, testy,
bezpečnost. Každá věta musí nést informaci.

## Krok 4 — HANDOFF, paměť, báze

Tady ne. `docs/HANDOFF.md` zarovnej jen fakticky jako ostatní dokumenty (čísla, verze, cesty).
Nový handoff, paměť a zápis do báze dělá `/handoff`.

## Krok 5 — Kontrola

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
ls -d tests test pytest.ini tox.ini pyproject.toml go.mod Cargo.toml 2>/dev/null
command grep -l '"test"' package.json 2>/dev/null; command grep -l '^test:' Makefile 2>/dev/null
```

Testy nejsou → napiš to. Jsou → spusť je runnerem projektu a vypiš výsledek, i když selžou
(bez `|| true` a `2>/dev/null`). Pak síto a diff:

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
python3 "<složka skillu>/tvrde-tokeny.py" porovnej "$(git rev-parse --absolute-git-dir)/uklid-docs-snimek.json" .
git diff --stat -- .
```

Výpis není brána, ale seznam k posouzení: smazaná zastaralá sekce odstraní i své údaje. Změněné číslo, příkaz, cestu nebo řádek tabulky oprav zpět podle
snímku. Síto porovnává množiny v rámci souboru, takže **nezachytí** změnu na hodnotu, která v souboru
už jinde je, znaménko, jednotky a identifikátory bez backticků — ty projdi v `git diff` očima.
Návratový kód síta: 0 = tvrdé údaje beze změny, 1 = změny k posouzení (výpis výše), 2 = snímek chybí
nebo nepatří k rozsahu → mechanická kontrola neproběhla; řekni to.

**Append-only a referenční soubory** zkontroluj zvlášť: `git diff --numstat --relative -- <soubor>` (v kořeni
projektu). Append-only = 0 smazaných řádků, referenční data = prázdný výstup; jinak
`git checkout <rollback bod> -- <soubor>`.

## Krok 6 — Commit

```bash
cd "<kořen projektu potvrzený v 0a>" || exit 1
git add -A -- . && git commit -q -m "uklid-docs: úklid a zarovnání dokumentace" -- .
git status --short -- .; echo "--- mimo kořen:"; git -C "$(git rev-parse --show-toplevel)" status --short | command grep -v '^?? '
```

Zbyde-li v projektu něco necommitnutého, řekni to. Mimo projekt nesmí být nic, co jsi změnil ty;
cizí změny jen vyjmenuj. Klíče, účty ani lokální nastavení do gitu nepatří. **Push jen se souhlasem
uživatele**, jinak do shrnutí „commit `<hash>` zůstal lokálně" a „Potvrď: git push do `<remote>/<větev>`".

## Krok 7 — Shrnutí

Stručně: co se uklidilo, kolik dokumentů je zarovnaných, o kolik řádků jsou kratší, výsledek testů
a síta, zda se pushovalo, a rollback bod z 0c ve správném znění („snapshot `<hash>`", nebo „strom byl
čistý, návrat na `<hash>`"). Končí-li zároveň session, doporuč spustit `/handoff`.
