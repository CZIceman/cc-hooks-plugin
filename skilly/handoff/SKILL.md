---
name: handoff
description: Konec session v libovolném projektu. Propíše do znalostní báze Second Brain vše důležité, co se v session zjistilo (i slepé uličky a chyby, ať se neopakují), uloží práci do gitu a pushne ji na remote, zapíše do HANDOFF rozdělanou práci a další krok a vypíše prompt pro další okno. Použij, když uživatel říká „končíme", „handoff", „předej" apod. Spouští jen uživatel příkazem /handoff.
disable-model-invocation: true
---

# /handoff — konec session: nic se neztratí

Po konci session zmizí všechno, co je jen v kontextu. Handoff zajistí tři věci:
1. **znalosti** (zjištění, závěry, slepé uličky, chyby) jsou ve znalostní bázi, kde je najde každá další session,
2. **práce** je v gitu a na remote,
3. **další session ví, kde navázat** (`HANDOFF.md`: rozdělané a další krok).

Dokumentaci projektu handoff nekontroluje ani neopravuje; ta se mění ve stejném commitu jako kód.
Piš jazykem projektu. Každé selhání řekni nahlas. Proměnné shellu mezi voláními nepřežijí, proto každý
blok začíná `cd "<kořen>" || exit 1` a potřebné hodnoty si počítá sám. `<kořen>` = adresář projektu,
na kterém se v session pracovalo (může být podsložkou repa). Pravidla projektu (`CLAUDE.md`) mají přednost.

## 1 — Stav projektu (jedno volání)

Rozsah „tato session" = od posledního commitu `HANDOFF.md` (konec minulého předání) po HEAD, plus necommitnuté.
Určuje se hashem, ne časem.

```bash
cd "<kořen>" || exit 1
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "NENÍ GIT REPO: $PWD"; exit 0; }
git rev-parse -q --verify HEAD >/dev/null || { echo "REPO BEZ COMMITŮ: $PWD"; git status --short -uall -- .; exit 0; }
H=docs/HANDOFF.md; [ -f "$H" ] || { [ -f HANDOFF.md ] && H=HANDOFF.md; }
B=$(git log -1 --format=%H -- "$H")
echo "projekt: $PWD | větev: $(git branch --show-current) | HEAD: $(git rev-parse --short HEAD) | remote: $( (git remote get-url origin 2>/dev/null || echo žádný) | sed -E 's#://[^/@]+@#://***@#') | HANDOFF: $H | minulý handoff: ${B:0:7}"
if [ -n "$B" ]; then
  echo "--- commity od minulého handoffu:"; git log --format='%h %ad %an: %s' --date=short "$B..HEAD" -- .
  echo "--- změněné soubory od minulého handoffu (commitnuté i necommitnuté):"; git diff --name-only --relative "$B" -- .
else
  echo "--- HANDOFF v gitu ještě není; posledních 20 commitů:"; git log --format='%h %ad %an: %s' --date=short -20 -- .
fi
echo "--- necommitnuté teď:"; git status --short -uall -- .
```

- **Není git repo:** řekni to a pokračuj krokem 2 a 3; HANDOFF založ jako `HANDOFF.md`, krok 4 vynech.
- **Repo bez commitů:** kroky 2 a 3 normálně, v kroku 4 se zeptej, jestli udělat první commit.
- Commity, které nepoznáváš z této session (jiný agent, jiný stroj), vypiš ve shrnutí zvlášť jako cizí.
- Je-li HANDOFF v „necommitnuté teď" a v session jsi ho neměnil, má v něm rozdělanou práci někdo jiný:
  **zastav a zeptej se**, než na něj sáhneš.

## 2 — Znalostní báze (hlavní krok)

Do báze patří **všechno důležité, co se v session zjistilo a může se v budoucnu hodit**:
- **slepé uličky a chyby**: co nefungovalo, doslovná chybová hláška, proč to selhalo, co zabralo místo toho
  (ať to nikdo neopakuje; `status: slepa-ulicka` nebo sekce `## Co nefungovalo`),
- **zjištění**: nesamozřejmé chování nástrojů, systémů, služeb,
- **závěry a rozhodnutí** i s důvodem,
- **fakta k opakovanému použití**: adresy, účty (bez hesel), verze, kdo co spravuje.

Nepatří tam: rozpracovaný stav projektu (ten jde do HANDOFF), hesla a tokeny.

Postup:
1. Nejdřív si z konverzace **vypiš seznam kandidátů** (jedna věta na každý). Projdi celou session, ne jen konec.
2. Konektor Second Brain: `pravidla` a před prvním zápisem `pravidla(cast="zapis")` (jednou za session, řiď se jimi). U každého kandidáta `hledej` (1–3 klíčová slova).
   - Záznam k tématu existuje → `cti` a **přepiš ho** s novým zjištěním (`expected_revision` z `cti`).
   - Neexistuje → nový záznam podle `sablony/typy-zaznamu.md`.
   - `zapis` s `kdo` = `cc-` (Claude Code), `codex-` nebo `opencode-` + `hostname -s` a `proc` (jedna věta). Jedna věc na záznam.
   - Značka ověření: `test` jen pro to, co bylo v této session opravdu spuštěno a výsledek viděn.
3. Zapsané je jen to, co `zapis` potvrdil (cesta + revize).
4. Chybí-li konektor nebo nástroj `zapis`: napiš „zápis do báze neproběhl: chybí zapis — obnov konektor
   (`/mcp` → reconnect)" a vypiš navržené záznamy (cesta, title, 1–3 věty). Lokálně nic neukládej.
5. Nebylo-li nic důležitého, napiš výslovně „nic k zápisu do báze" a jednou větou proč.

## 3 — HANDOFF (kde další session naváže)

Soubor z kroku 1 (když neexistuje: `docs/HANDOFF.md`, je-li složka `docs/`, jinak `HANDOFF.md`).
**Upravuj po sekcích nástrojem Edit, nepřepisuj celý soubor.** Sekce se stálým obsahem, které session nezměnila,
nech beze změny. Aktualizuj:
- **hlavičku:** datum, větev, HEAD,
- **Rozdělané:** co je napůl hotové, v jakém stavu, co chybí,
- **Další krok:** hlavní úkol první, konkrétně,
- **Neověřené:** co je napsané, ale nevyzkoušené,
- hotové z této session odeber z „Rozdělané" a „Další krok"; co už neplatí, smaž.
- soubor má nejvýš jednu stranu (asi 60 řádků), nová session ho čte celý. Je-li delší, zkrať ho: průběh je v historii
  gitu, návody a popis patří do README nebo `docs/`.

Zjištění a slepé uličky sem **nepiš**, jsou v bázi; nanejvýš odkaz `znalosti/…` na záznam.
Značky: [T] jen u toho, co bylo v této session spuštěno a výsledek viděn; [K] z kódu, konfigurace nebo gitu;
[D] tvrdí dokumentace; [O] odhad. Převzatou značku nezvyšuj.

## 4 — Git a remote

```bash
cd "<kořen>" || exit 1
H=docs/HANDOFF.md; [ -f "$H" ] || H=HANDOFF.md
git add -- "$H" && git commit -q -m "handoff: <datum> — <další krok>" -- "$H" && git log -1 --format='commit %h' -- "$H"
echo "--- necommitnuté po commitu:"; git status --short -uall -- .
```

- `-- "$H"` zaručí, že se commitne jen HANDOFF; jiné soubory v indexu zůstanou, jak jsou.
- **Zbylé necommitnuté soubory** vypiš a zeptej se, zda je commitnout (a s jakou zprávou). Sám je necommituj:
  nevíš, co je rozpracované.
- **Push:** když má repo remote a pravidla projektu push z tohoto stroje nezakazují, pushni sám:

```bash
cd "<kořen>" || exit 1
git remote get-url origin >/dev/null 2>&1 || { echo "remote není, push se nedělá"; exit 0; }
git push -u origin HEAD 2>&1 | sed -E 's#://[^/@]+@#://***@#g'; echo "push rc=${PIPESTATUS[0]}"
```

  Při chybě (odmítnutý push, konflikt, bez práv) nic nevynucuj (žádné `--force`, `pull`, `rebase`),
  vypiš důvod a navrhni řešení.

## 5 — Shrnutí a prompt

Stručně, jen tyto body:
- **báze:** zapsané záznamy (cesta, revize), nebo „nic k zápisu" / „neproběhl",
- **git:** commit HANDOFF, push (ano/ne/proč), necommitnuté zbytky,
- **cizí commity** v rozsahu, pokud byly,
- **dokumentace (jen fakt):** změněné soubory mimo dokumentaci a změněná dokumentace v rozsahu z kroku 1.
  Nic nehodnoť; když se kód měnil a dokumentace ne, napiš jen to.

Pod to prompt v code bloku (handoff neopisuj, jen nasměruj):

```
Pokračujeme na projektu <NÁZEV> (<jedna věta>). Repo <cesta> (větev <větev>), komunikuj česky.
Načti <HANDOFF>. Hlavní úkol: <další krok>.
Začni v plan mode: navrhni první krok, odsouhlasíme, pak implementuj.
```
