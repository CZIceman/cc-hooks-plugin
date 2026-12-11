# reference.md - kostry zadání pro úrovně 2-4

Kostry jsou nabídka, ne šablona k vyplnění. Použij jen řádky, které u konkrétního úkolu snižují riziko chyby nebo přepracování.

## Úroveň 2 - nejasný problém / chyba

```
Cíl: Najít a opravit příčinu <symptom>.
Kontext: <co uživatel uvedl: hláška, kdy se to děje, co se změnilo>
Postup:
1. Reprodukuj problém (nejmenší spolehlivý postup). Nepodaří-li se, zastav a napiš, co chybí.
2. Najdi příčinu a dolož ji (výpis, řádek kódu, log). Nejdřív cíleně vyhledej <klíčové slovo / hlášku>, nečti celý repozitář.
3. Oprav příčinu, ne symptom. Změnu drž co nejmenší.
Ověření a hotovo: původní reprodukce už selhání nevykazuje; související kontroly prošly.
Na konci uveď: příčinu s důkazem, co bylo ověřeno, výsledky kontrol, zbývající nejistoty.
```

## Úroveň 3 - větší změna

```
Cíl: <funkce / změna>
Kontext: <co uživatel uvedl; odkazy na relevantní místa, pokud jsou doložená>
Rozsah a omezení: <co je součástí; co ne>; bez nesouvisejícího refaktoringu a nových závislostí.
Postup:
1. Stručně prozkoumej dotčená místa (cíleně).
2. Navrhni krátký plán (kroky, dotčené soubory, rizika) a počkej na schválení.
3. Implementuj po krocích; po každém kroku rychlá kontrola.
Ověření a hotovo: <akceptační chování, jak ho ověřit>
Na konci uveď: co bylo ověřeno, výsledky kontrol, zbývající nejistoty.
```

Plán ke schválení vynech, pokud je změna rozsáhlá, ale jednoznačná a snadno vratná.

## Úroveň 4 - kritická změna

K úrovni 3 přidej:

```
Rizika: <vyjmenuj konkrétní scénáře: ztráta dat, výpadek, zpětná kompatibilita, oprávnění>
Ověření rizik: pro každé riziko uveď, jak bylo ověřeno.
Vratnost: záloha nebo postup návratu před nevratnou operací; nevratné kroky jen po výslovném potvrzení.
[návrh] Nezávislá kontrola změny (druhý průchod / review) před nasazením.
```

## Pokračování rozpracovaného úkolu

```
Cíl: Dokončit <úkol>.
Kontext: Nejdřív zjisti aktuální stav (git status / poslední změny / HANDOFF poznámka, pokud existuje). Nic nepřepracovávej, co už funguje.
Ověření a hotovo: ...
```

Pokud stav nelze zjistit (chat bez přístupu k projektu a uživatel kontext nevložil), polož jednu otázku „Kde jsme skončili / co zbývá?“ - zde volby nedávají smysl, nech volnou odpověď.

## Dobrá vs. zbytečná otázka

- Dobrá: „Má export obsahovat i smazané záznamy?“ - mění výsledek.
- Dobrá: „Smím měnit veřejné API, nebo musí zůstat kompatibilní?“ - mění rozsah.
- Zbytečná: „V jakém souboru je funkce X?“ - agent dohledá.
- Zbytečná: „Chcete testy?“ u drobné změny - rozhodni přiměřeně sám.

## Příklady

**Úroveň 1 - téměř beze změny**

Vstup: `prejmenuj promenou usrNm na userName v utils.py`
Výstup:
```
Přejmenuj proměnnou usrNm na userName v utils.py včetně všech jejích použití v projektu. Ověř, že v kódu nezůstal žádný výskyt usrNm.
```

**Úroveň 2 - nejasná chyba**

Vstup: `po prihlaseni to obcas hodi 500 nevim proc`
Výstup:
```
Cíl: Najít a opravit příčinu občasné chyby HTTP 500 po přihlášení.
Kontext: Uživatel uvádí, že se to děje občas; další podrobnosti nejsou známé.
Postup:
1. Cíleně dohledej v logu a kódu přihlašovacího toku výskyty chyby 500 a její stack trace.
2. Urči podmínky, kdy nastává, a pokus se ji reprodukovat.
3. Oprav příčinu, ne symptom; změnu drž minimální.
Ověření a hotovo: reprodukce už chybu nevyvolá; přihlášení funguje v běžném i zjištěném hraničním případě.
Na konci uveď: příčinu s důkazem, co bylo ověřeno, výsledky kontrol, zbývající nejistoty.
```
(Kdyby záleželo na prostředí, zeptej se ještě před sepsáním zadání volbami: „Kde chyba nastává? a) produkce (doporučeno ověřit) b) vývojové prostředí“ - mění, co smí agent spouštět.)

**Neprogramátorské zadání**

Vstup: `napis mail dodavateli ze posunujeme termin o 2 tydny`
Výstup:
```
Napiš zdvořilý e-mail dodavateli s oznámením, že termín posouváme o 2 týdny.
```
Předpoklady: [předpoklad] důvod posunu neuvádět; [předpoklad] původní termín neznám, v textu ponech místo „<původní termín>“.
