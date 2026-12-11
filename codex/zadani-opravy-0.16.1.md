# Zadání pro Codex: opravy po kontrole verze 0.16.0 → 0.16.1

Komunikuj se mnou (Marek) česky. Řiď se ~/.codex/AGENTS.md (smlouva `STAV:`, hotovo až po ověření).

## Výchozí stav
Repo `/home/marek/cc-hooks-plugin`. Claude zkontroloval větev `codex-parita` (4556d7f, 0.16.0) a lokálně ji sloučil do `main`. Main je o 1 commit napřed před origin a není pushnutý. Pracuj ve větvi `codex-opravy` založené z lokálního `main`. Nepushuj a na `main` nesahej, opravy zkontroluje a sloučí Claude.

Mimo commit zůstávají pracovní soubory `codex/zadani-parita.md` a `codex/zadani-opravy-0.16.1.md` (tento soubor). Necommituj je a nemaž je.

## Nálezy k opravě

### 1. Čtení tajného souboru přesměrováním: oprava pro Claude i Codex
- Stav: `cat < ~/.ssh/id_rsa` strážce v Claude Code **povolí bez okna**, kdežto `cat ~/.ssh/id_rsa` správně vyvolá okno (`ask`). Ověřeno na `main` i na 0.16.0. Kontrola přesměrování `<` a kontrola `is_secret(real(…))` (skutečná cesta po symlinku) platí jen pro Codex (`hooks/pretool-guard.py`, kolem řádku 603 a v kontrole čtení tajemství `is_secret(a) or (CODEX and …)`).
- Oprava: obě kontroly platí pro oba klienty. Claude u nich vyvolá okno (`ask`) a Codex akci zamítne, jako u ostatních rizik. Žádná logika navíc, jen odstranit podmínku `CODEX`.
- Testy v `tests/test-hooks.py` pro režim Claude:
  - `cat < ~/.ssh/id_rsa` → ask,
  - `cat 0< ~/.ssh/id_rsa` → ask,
  - symlink v projektu ukazující na zkušební tajný soubor → ask,
  - `cat < soubor.txt` v projektu → allow.

  Tajný soubor vytvoř jen jako zkušební kopii v dočasném adresáři. Skutečný klíč nečti.

### 2. Zálohy se při každé aktualizaci hromadí
- Stav: `write_if_changed` v `hooks/codex-start.py` (řádky 34–43) zazálohuje každý přepisovaný soubor a druhou a další zálohu pojmenuje podle času. Nic je neuklízí. Ověřeno: po dvou změnách `stop-guard.py` vzniklo `marek-hooks/stop-guard.py.pred-pluginem` i `…pred-pluginem-<čas>`. Každá nová verze pluginu tak v `~/.codex` přidá novou sadu záloh souborů, které jsou stejně v gitu.
- Oprava podle pravidla „zálohovat jen to, co nevytvořil plugin“:
  - Skripty v `marek-hooks/`: nikdy nezálohovat, patří pluginu.
  - `AGENTS.md`: zálohovat jen soubor **bez** značky pluginu (ruční soubor). Tak to bylo do 0.15.2 a test „bez zálohy (soubor byl od pluginu)“ v `tests/test-codex-start.py` vrať do původní podoby.
  - `hooks.json`: zálohovat jednou, při prvním zápisu pluginu, jako `hooks.json.pred-pluginem`, a jen pokud ještě neexistuje. Cizí záznamy se zachovávají, další zálohy proto nejsou potřeba.
- Testy: opakovaná instalace a změna zdroje skriptu nevytvoří žádnou další zálohu. Ruční `AGENTS.md` bez značky se zazálohuje. První zápis do cizího `hooks.json` vytvoří jednu zálohu.

### 3. Text zamítnutí v Codexu: přesný příkaz pro Marka
- Stav: `CODEX_ASK` (`hooks/pretool-guard.py:48`) říká jen „Sděl Markovi důvod a nech rozhodnutí na něm“. Moje pravidlo je: při blokaci pojistkou jedna věta proč a jeden přesný příkaz, který spustím sám.
- Oprava: text ať Codexu řekne, že má napsat jednou větou co a proč. U příkazu ať přidá přesný příkaz, který Marek spustí sám. U úpravy souboru přesně, co a kde změnit. Žádné náhradní cesty kolem pojistky. Jestli Codex TUI umí spustit příkaz přes `!příkaz`, ověř v jeho dokumentaci nebo nápovědě. Když ano, uveď to v textu. Když to doložit nejde, napiš jen „spusť v terminálu“.
- Test: deny v režimu Codex obsahuje nový text.

### 4. Doložit, co bylo jen simulované (bez instalace do skutečného ~/.codex)
Z existujících přepisů v `~/.codex/sessions` (jen čtení, vypisuj pouze jména nástrojů a typy událostí, žádný obsah zpráv ani tajemství) zjisti:
- pod jakým jménem Codex volá nástroje Second Brain (sedí na `mcp__second[-_]brain__…`?),
- jestli je v přepisech `spawn_agent` a jaké má vstupní pole (sedí kontrola smlouvy na `message`/`prompt`?),
- jestli hook dostává u subagenta `agent_id`.

Co z přepisů doložit nejde, napiš jako „neověřeno“ a přesně popiš, jak to ověřím já po nasazení. Zjištění, která mění kód, oprav a otestuj.

## Pravidla práce
- Jeden zdroj pravdy, nejjednodušší řešení, žádné kopie logiky.
- Všech sedm sad musí projít:
  `python3 tests/test-hooks.py`, `python3 tests/test-dohled.py`, `python3 tests/test-codex-start.py`, `python3 tests/test-stop.py`, `python3 tests/test-ack.py`, `python3 tests/test-statusline-start.py`, `python3 tests/test-codex-parita.py`.
  Spouštěj je se skutečným HOME. `test-hooks.py` s podvrženým HOME hlásí falešné chyby.
- Dokumentace ve stejném commitu: README (sekce Codex a historie verzí: 0.16.1), verze v `.claude-plugin/plugin.json` = 0.16.1. Jeden commit.
- Neinstaluj do skutečného `~/.codex`, nesahej na `~/.claude/`, nic nezapisuj do Second Brain, nic nemaž. Nevypisuj hesla, tokeny ani klíče. Před commitem projdi diff na tajemství.

## Hlášení
Začni `STAV: hotovo` nebo `STAV: chyba`. Uveď commit a větev, co se změnilo u každého nálezu (soubor:řádek), výstupy všech sedmi testů, zjištění k bodu 4 (doloženo / neověřeno a jak ověřit) a co z toho by se mělo zapsat do báze (jedním řádkem).
