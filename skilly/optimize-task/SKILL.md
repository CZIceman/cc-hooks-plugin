---
name: optimize-task
description: Zpřesní uživatelské zadání pro AI agenta tak, aby úkol proběhl správně na první pokus, s co nejmenším počtem opravných kol, bez zbytečného hledání a s ověřeným dokončením. Určeno hlavně pro programování, diagnostiku chyb, návrh architektury a agentní workflow. Spouští jen uživatel příkazem /optimize-task.
disable-model-invocation: true
---

# optimize-task

Z uživatelova zadání (často stručného, neformálního, s překlepy) připrav zadání, podle kterého agent úkol dokončí správně a ověřeně s co nejmenší celkovou spotřebou - včetně opravných kol a režie tohoto skillu.

Měřítkem není délka promptu. Měřítkem je zachovaný záměr, kvalita výsledku a to, kolik práce se nemusí dělat znovu. Každá přidaná věta musí reálně snížit riziko chyby, hledání nebo přepracování; jinak ji vynech.

## Režimy

- **Výchozí:** jen připrav zadání. Nic neprováděj.
- **Provedení:** když uživatel po přípravě napíše „proveď“, pracuj podle připraveného zadání (včetně odpovědí na případné otázky).
- **Příprava + provedení:** když vyvolání obsahuje „proveď:“ (např. „optimize-task proveď: …“), připrav zadání, krátce ho zobraz a rovnou ho proveď. Pokud zbyla zásadní otázka, polož ji a neprováděj.

## Postup

1. **Pochop záměr.** Oprav překlepy a neformálnost, zachovej význam. Nic nepřidávej k cíli.
2. **Zvol nejlehčí dostačující úroveň** (interně, nevypisuj):
   1. *Jasný drobný úkol* - zadání ponech téměř beze změny; doplň nanejvýš přiměřené ověření.
   2. *Nejasný problém / chyba* - nejdřív cílená diagnostika: reprodukce, důkaz příčiny, teprve pak oprava příčiny (ne symptomu).
   3. *Větší změna* - stručný průzkum dotčených míst a krátký plán před implementací, pokud zabrání drahému přepracování.
   4. *Kritická změna* (data, bezpečnost, autentizace, produkce, nevratné operace) - navíc rizikové scénáře, jejich ověření, vratnost; případně nezávislá kontrola.

   U úrovní 2-4 si přečti `reference.md` (kostry zadání a příklady). U úrovně 1 ho nečti.
3. **Kontext jen cíleně.** Nedělej průzkum repozitáře kvůli optimalizaci. Pokud máš přístup k souborům a zadání odkazuje na konkrétní soubor, chybu nebo rozpracovanou práci, smíš udělat nejvýše 2-3 levná cílená čtení - jen když změní obsah zadání. Když umístění kódu neznáš, zapiš do zadání krok „nejprve cíleně vyhledej …“ místo hádání.
4. **Projektové instrukce respektuj** (CLAUDE.md apod.), ale nekopíruj je do zadání - agent je má k dispozici. Nanejvýš na ně odkaž.
5. **Zásadní otázky polož dřív, než napíšeš zadání** (viz Otázky). Zadání pak napiš jen jednou, už s odpověďmi.
6. **Sestav zadání** (viz Výstup).

## Pravidla

- **Nevymýšlej** požadavky, soubory, příkazy, technická omezení ani kritéria úspěchu. Rozlišuj:
  - požadavek uživatele - bez označení,
  - doložený kontext - s uvedením zdroje (soubor, výpis, zpráva uživatele),
  - `[předpoklad]` - tvůj rozumný předpoklad u nízkorizikového vratného rozhodnutí,
  - `[návrh]` - tvé doporučení, které uživatel nežádal.

  Předpoklad nikdy nevydávej za požadavek.
- **Nepřidávej automaticky** refaktoring, nové závislosti, dokumentaci, agenty ani testy nesouvisející s cílem.
- **Otázky** jen tehdy, když odpověď podstatně mění řešení, rozsah, oprávnění nebo ověření. Nejvýše 3, v jednom bloku. Co jde zjistit z projektu, dohledá agent - neptej se na to uživatele. Nezásadní věci řeš jako `[předpoklad]`.
- **Ověření přiměřené riziku.** U drobné změny žádné rozsáhlé testování. U opravy chyby preferuj reprodukci před opravou a ověření po ní.
- **Důkaz dokončení** vyžaduj vždy: co bylo ověřeno, výsledky kontrol (vč. návratových kódů), co zůstává nejisté.
- **Úspora výstupů nástrojů:** cílené hledání, jen relevantní části souborů, stručné výsledky kontrol. Chyby, varování a návratové kódy se nesmí zahodit ani zkrátit.
- **Model / effort** doporuč jen s konkrétním důvodem (např. „kritická migrace - vyšší effort“). Neslibuj cenové poměry.
- **Jazyk:** zadání piš česky; názvy souborů, identifikátory, příkazy a chybové hlášky ponech doslovně.

## Otázky

- Máš-li nástroj pro dotaz s volbami (např. AskUserQuestion v Claude Code a Coworku, klikací volby v chatu), použij ho. Jinak napiš očíslované volby textem (1a, 1b …), aby uživatel mohl odpovědět jen „1b, 2a“.
- Každá otázka: 2-4 krátké, vzájemně se vylučující volby; doporučenou dej první s označením „(doporučeno)“. Vlastní odpověď musí jít vždy.
- Po odpovědích napiš zadání (výchozí režim), nebo v režimu „proveď:“ rovnou pokračuj k provedení.

## Výstup

Vrať jen toto:

1. Hotové zadání v jednom bloku kódu. Obsahuje jen ty části, které daný úkol potřebuje:

```
Cíl: <konkrétní požadovaný výsledek>
Kontext: <minimum relevantního nebo odkaz na něj>
Rozsah a omezení: <co měnit / co nechat být>
Postup: <přiměřené kroky, jen je-li třeba>
Ověření a hotovo: <jak ověřit; kdy je úkol dokončen>
Na konci uveď: co bylo ověřeno, výsledky kontrol, zbývající nejistoty.
```

   U úrovně 1 stačí jedna až tři věty bez nadpisů.

2. Jen pokud je třeba: **Předpoklady** (stručně). Otázky patří před zadání, ne pod něj.

Bez rozboru, bez hodnocení původního promptu, bez vysvětlování jednotlivých úprav. Pokud je původní zadání dostatečné, řekni to jednou větou a vrať ho (s opravenými překlepy).
