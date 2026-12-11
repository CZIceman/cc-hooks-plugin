---
name: vytah
description: Výtah dokumentů do znalostní báze Second Brain. Použij, když uživatel přiloží soubor nebo složku (PDF, Word, Excel, CSV, obrázek, sken, fotka) a řekne „udělej výtah“, „vytěž dokument“, „ulož to do báze“ a podobně. Originál nahraje do příloh báze (server ho převede na PDF a doplní OCR), z textu napíše výtah s odkazy na strany a uloží ho do znalostí. Funguje v Claude Code, v Coworku i v chatu se spouštěním kódu.
---

# Výtah dokumentu do báze Second Brain

Cíl: originál je v `prilohy/` báze, v `znalosti/` je výtah, který řekne, co dokument je, co je kde a co je
v něm důležité, s odkazem na stranu u každého faktu. Fulltext celého dokumentu pak najde `hledej`, výtah
proto nemusí opisovat všechno.

Nástroje jsou z konektoru Second Brain (když nejsou vidět, načti je přes ToolSearch „Second Brain“).
Skripty `tabulky.py` a `kontrola.py` jsou ve složce tohoto skillu (v Claude Code `${CLAUDE_SKILL_DIR}`).
Spouštěj je vždy přes `python3 <cesta>/skript.py`, příznak spustitelnosti se při rozvozu ztrácí.

## 0 Příprava

1. `pravidla` a `pravidla(cast="zapis")`, pokud je v této konverzaci ještě nemáš. Řiď se jimi (slovník oborů,
   formát záznamu, §1b přepis místo přílepku). Když `pravidla` nemá parametr `cast`, máš staré schéma
   nástrojů: řekni uživateli, ať spustí novou konverzaci nebo session, a skonči.
2. `kdo`: v Claude Code `cc-` + `hostname -s`, v Codexu `codex-` + `hostname -s`, v OpenCode `opencode-` + `hostname -s`,
   v Coworku `cowork`, v chatu `chat-web` nebo `mobil`.
3. Vstupy: soubory z přílohy nebo složky (v chatu obvykle `/mnt/user-data/uploads`). U složky projdi všechno.
   Podporované typy: pdf, doc, docx, odt, rtf, txt, xls, xlsx, ods, csv, ppt, pptx, odp, jpg, jpeg, png, tif, tiff.
   Jiné vynech a na konci je vyjmenuj.

## 1 Nahrání originálů

Pro každý soubor:
1. Jméno do `prilohy/`: malá písmena bez diakritiky, číslice, tečka a pomlčka, přípona zůstává
   (`Smlouva Novák.DOCX` → `smlouva-novak.docx`).
2. `md5sum` a velikost v bajtech (`stat -c %s`).
3. **Duplicita:** `hledej` na název dokumentu a na md5. Když výtah s tímto md5 už existuje, nic nenahrávej
   a výtah jen zkontroluj nebo doplň (krok 6, úprava). Když existuje starší verze dokumentu, výtah se
   přepíše, nezakládá se druhý.
4. `priloha_nahrat(jmeno, velikost, md5, oblast="prilohy", kdo)` a hned příkaz, který vrátí:
   `curl -sS --fail-with-body -T <soubor> '<url>'`. Zapamatuj si `cesta` z odpovědi (může mít `-v2`).

## 2 Převod a OCR

`priloha_stav(cesta)` opakuj po 5 s, dokud `stav` není `hotovo` nebo `chyba` (`ceka`, `bezi`, `indexuje`
= čekej; OCR stovky stran trvá minuty, uživateli dej vědět, že se čeká). Z výsledku si vezmi:
`pdf` (na tuto cestu odkazuj), `stran`, `ocr_strany`, `nejiste_strany`, u tabulek `tabulky`.
Při `chyba` napiš uživateli doslovnou chybu a u toho souboru skonči.

## 3 Rozsah a cena, než začneš číst

- **Úroveň:** výchozí je **krátký výtah**. **Podrobný** jen když o něj uživatel řekne, nebo u smluv,
  posudků a právních textů (obor `pravo`), kde záleží na formulaci.
- **Odhad ceny:** čtení stojí zhruba 1 500–2 000 tokenů na stranu (odhad), sestavení výtahu 10–30 tisíc.
  Uživateli napiš počet stran, úroveň a odhad. **Nad 100 stran nebo nad 50 tisíc tokenů se nejdřív zeptej.**
- **V chatu** (bez subagentů) čteš všechno sám a celé to zůstane v konverzaci: nad 30 stran doporuč
  Cowork nebo Claude Code a pokračuj jen na výslovné přání.

## 4 Opis po blocích (levný model)

Text stran ber z `priloha_stav(cesta, strana_od, strana_do)` (nejvýš 50 000 znaků na volání, pokračuj
od `dalsi_strana`). Bloky po 10–20 stranách.

- **Claude Code, Cowork:** každý blok dej subagentovi s modelem **haiku**. **Chat** a dokument do 5 stran:
  blok zpracuj sám, ale stejným zadáním a se stejnou kontrolou.
- Zadání bloku (doslova):
  > Vypiš fakta, která v textu stran jsou. Každý řádek „- fakt (str. N)“. Čísla opiš doslova i s jednotkami,
  > nic nepřepočítávej a nedoplňuj. Názvy kapitol a sekcí vypiš jako „# nadpis (str. N)“. Tabulku nepřepisuj:
  > napiš jen „TABULKA: o čem je (str. N)“. Obrázek nebo schéma: „SCHÉMA: co ukazuje (str. N)“.
  > Co je nejasné, nečitelné nebo si protiřečí, napiš jako „NEJISTÉ: … (str. N)“.
- **Kontrola bloku (vždy, i u krátkého dokumentu a i když opisuješ sám):** ulož strany bloku jako JSON
  `{"N": "text"}` a opis jako `fakty.md`, pak `python3 kontrola.py strany.json fakty.md`. Návratový kód 1 nebo podezřele krátký opis (méně než
  2 řádky na stranu s textem) = blok zopakuj se silnějším modelem (**sonnet**) a znovu zkontroluj.
  Co zůstane chybné, jde do sekce Nejisté.

- **Strany s OCR** (`ocr_strany` z kroku 2): kontrola proti textu nestačí, protože chyba může být už
  v textu z OCR. OCR plete hlavně „±“ a „+“, „l“ a „1“, „O“ a „0“, „°“, desetinnou čárku a tečku.
  Každé číslo, jednotku a znaménko z těchto stran ověř proti **obrázku strany**. PDF stáhni přes `odkaz`
  a curl a stranu si prohlédni (v Claude Code nástrojem Read s parametrem `pages`, jinde převodem strany
  na obrázek, např. `pdftoppm -f N -l N -png -r 150`). Co opravíš podle obrázku, napiš do Nejisté
  („OCR: ±0,3, opraveno podle obrázku str. N“). Co ani z obrázku nepřečteš, nech jako nejisté.

## 5 Tabulky a schémata

- **Tabulky podle polohy, ne modelem:** pro každou „TABULKA (str. N)“ zavolej
  `priloha_stav(cesta, strana_od=N, strana_do=N, rozlozeni=true)`, text ulož do souboru a spusť
  `python3 tabulky.py tabulka.txt` (do souboru vystřihni jen řádky tabulky; `--zahlavi N` = počet řádků
  záhlaví, když ho skript neurčí sám). Hodnoty v řádcích převezmi beze změn. Buňky s „?“ jdou do výtahu
  s poznámkou „ověř v originálu str. N“. Nejisté **záhlaví** (např. jednotky pod čísly) smíš doplnit
  z obyčejného textu strany, když je jednoznačné, a napiš to do Nejisté.
- **Tabulky z Excelu a CSV** má `priloha_stav` v `tabulky` jako CSV po listech: to jsou data, převezmi je
  přímo (u velkých jen záhlaví, počet řádků a pár řádků pro ukázku).
- **Schémata, výkresy, fotky:** nepopisuj detaily, odkaž na stranu originálu.

## 6 Sestavení výtahu (silnější model: v Claude Code a Coworku ty, ne haiku)

1. **Soupis pokrytí:** z nadpisů a obsahu dokumentu vypiš, co má výtah pokrýt (každá kapitola jednou větou).
2. **Výtah** podle šablony (u krátkého jen sekce s hvězdičkou):

```markdown
---
title: "<co dokument je, ne co s ním>"
typ: reference
obor: <ze slovníku §3b; když nic nesedí, ostatni>
tags: [<obor>, <obor>/<podtema>]
aliases: [<název>, <zkratky>, <číslo dokumentu>, <slova, která by někdo hledal>]
created: <dnes>
updated: <dnes>
overeno: odhad
---
<První věta: co to je, od koho, jak je to velké.>

## Identifikace *
- Originál: [[<pdf>]] (<stran> stran), zdrojový soubor `<cesta originálu>`, md5 `<md5>`
- Vydání, datum, jazyk, platnost

## Co je kde *
- <kapitola> (str. N–M)

## Klíčová fakta *
- <fakt> ([[<pdf>#page=N|str. N]])

## Pozor *
- <varování, omezení platnosti, na co si dát pozor>

## Nejisté *
- OCR si nebylo jisté na str. …; tabulka str. N: buňky s „?“ ověř v originálu; co nešlo vytěžit

## <kapitola> (jen podrobný výtah)
```

   - Krátký výtah na jednu až dvě obrazovky. Dlouhý dokument = rozcestník a samostatné podvýtahy
     (`[[slug]]`), každý záznam do 256 kB.
   - Složka dokumentů: každý dokument vlastní výtah. Když tvoří celek, navíc jeden rozcestník.
   - Odkaz na přílohu `[[<pdf>#page=N|str. N]]`, kde `<pdf>` je cesta z `priloha_stav` (např.
     `prilohy/smlouva.docx.pdf`). Originál jiného typu uveď v Identifikaci.
3. **Kontrola úplnosti:** projdi soupis pokrytí proti výtahu a pak ještě jednou text stran s tím, co opis
   vynechal. Levný model vynechává hlavně **pokyny a zákazy** („před údržbou odpojte…“, „nesmí se měnit“),
   ty patří do Pozor. Co chybí, doplň, nebo napiš do Nejisté. Hodnoty ve výtahu jsou jen z kontrolovaných
   opisů nebo z textu stran, nic z paměti.

## 7 Zápis a ověření

1. Obor ze slovníku §3b, podtéma podle existujících (`hledej` na obor). Slug = téma dokumentu.
2. Nový záznam: `zapis(cesta, obsah, expected_revision=null, kdo, proc="výtah dokumentu <název>")`.
   Existující výtah (krok 1.3): `cti` → přepiš podle §1b → `zapis` s revizí.
3. `hledej` na dvě klíčová slova z výtahu: musí najít výtah i přílohu. Když ne, doplň `aliases`.
4. `overeno` nech `odhad`, dokud výtah někdo neprojde proti originálu. Výš ho posune jen ten, kdo to ověřil.

## 8 Hlášení uživateli (vždy)

- Co je uložené: cesta výtahu, cesty příloh (originál a PDF), počet stran, strany s OCR.
- Co je nejisté a kde to ověřit (strany).
- Kolik to stálo zhruba proti odhadu z kroku 3.
- Vynechané soubory a proč.
