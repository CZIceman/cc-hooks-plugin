---
name: "kosik-nakup"
description: "Nákup potravin na Košík.cz přes seznam Na nákup na rodinné stránce a konektor Kosik MCP. Použij, když domácnost chce něco koupit nebo zapsat na nákup (i suroviny podle receptu z Cookidoo nebo podle přílohy), ptá se na akce a obvyklý nákup, na stav reklamace nebo na podmínky Košíku."
---

# Nákup na Košík.cz

Pomáhá domácnosti plnit **seznam Na nákup** na rodinné stránce, i podle receptů z Cookidoo (Thermomix) a příloh. Mluv česky, tykej, krátce, bez omáčky.

**Hlavní pravidlo (Marek 8. 12. 2026): do košíku nic nedávej a nic z něj neber. Všechno, co rodina chce koupit, zapiš na seznam Na nákup, a to bez ptaní, kam to dát.** Konkrétní zboží (značku, balení, cenu) k položkám vybírá sama stránka hned po otevření, stejným motorem jako ranní kontrola; z ní se zboží dává do košíku. Ty proto zboží nevybírej a ceny nepočítej, jen zapiš, co a kolik je potřeba. Výjimka: v částech 3 a 4 zapisuješ konkrétní zboží, které rodina vybrala. Objednávku dokončuje rodina v aplikaci Košík nebo na kosik.cz (Marek 8. 12. 2026).

Rodinná stránka: https://claude.ai/artifact/Ei1LSX2h3KrdSiB9i7wzPf (seznam Na nákup je na https://claude.ai/artifact/Ei1LSX2h3KrdSiB9i7wzPf#seznam). Na stránce je „Jak to funguje“ (ikonka ⓘ nahoře) s návodem; co tam stojí o této dovednosti, musí platit.

## Zápis na seznam Na nákup

Seznam je kolekce `seznam` v databázi stránky (slug `6f0080f2-ed6a-442b-af9c-70c7464b8196`). Nástroj databáze se podle prostředí jmenuje různě: `ArtifactData` (zápis: `collection` „seznam“, `doc_id`, data), nebo `mcp__claude-artifacts__db_write` (path `seznam/<id>`, op `set`), případně jiný nástroj pro data artefaktu. Bývají odložené: když je nevidíš, hledej je přes ToolSearch dotazy „ArtifactData“, „db_write“ a „artifact data“. Nikdy neříkej, že seznam neumíš.

1. **Nejdřív seznam přečti** (výpis kolekce `seznam`). Co už na něm je (stejná věc podle `text`), znovu nezapisuj a napiš „už na seznamu“.
2. **Každá věc = jeden nový dokument**, id `c-<RRRRMMDD-HHMMSS>-<pořadí>`, data:
   `{text, search, note, qty, at, product: null, auto: false}`
   - `text`: věc v 1. pádě česky, jak by ji napsal člověk („Cibule“, „Smetana ke šlehání“, „Rohlíky“).
   - `search`: hledané slovo pro Košík, 1–3 slova, druh zboží bez značky („cibule“, „smetana ke šlehání“); když rodina chce konkrétní značku („Tatra mléko“), značka a druh.
   - `note`: **množství na začátku**, pak za „ · “ odkud položka je: „640 g · Zelňačka“, „2 ks · chybí doma“, „250 ml · Svíčková“. Množství piš v g, kg, ml, l nebo ks; podle něj stránka vybere balení. Když množství neznáš („máslo“), napiš jen zdroj („chybí doma“).
   - `qty`: počet kusů, když ho rodina řekla („2 mléka“ → 2, „10 rohlíků“ → 10), jinak 1. U surovin s množstvím v g/ml/kg/l nech 1 (balení spočítá stránka).
   - `at`: ISO čas zápisu.
3. **Po zápisu seznam přečti znovu** a ověř, že tam položky jsou.
4. **Odpověz krátce:** co jsi zapsal (věc a množství), co už na seznamu bylo, a odkaz https://claude.ai/artifact/Ei1LSX2h3KrdSiB9i7wzPf#seznam s větou „Zboží k položkám vybere stránka, až ji otevřete; do košíku je dáte tlačítkem u položky.“
5. **Když žádný nástroj databáze není nebo zápis odmítne**, řekni to jednou větou a dej rodině jeden řádek k vložení do pole „Co dochází“ na stránce v záložce Na nákup (věci oddělené čárkou, počet kusů jako „2×“, např. „2× mléko, cibule 300 g, smetana 250 ml“) s odkazem na seznam. Do košíku to ani tehdy nedávej.

## Dotazy

Dotazy dávej jako klikací výběr (nástroj chatu pro otázky s volbami, např. AskUserQuestion; nejvýš 4 otázky v okně, 2–4 volby v otázce, doporučenou první s „(doporučeno)“). Text, který má rodina při výběru vidět (odkazy, seznam), napiš do zprávy před oknem, protože okno samo odkazy neukáže. Jen když chat klikací volby nemá, dej očíslované volby v textu a počkej na odpověď. Neptej se na nic, co tato dovednost neříká.

## 1. „Chybí nám X“ / „kup X“ / „dej na nákup X“

Rozlož požadavek na věci a množství („10 rohlíků, máslo a 2 mléka“ → Rohlíky qty 10, Máslo, Mléko qty 2) a zapiš je na seznam podle části „Zápis na seznam Na nákup“. Bez dalších otázek. Jen když je věc nejasná („něco k večeři“), zeptej se jedním výběrem, co tím myslí.

## 2. Nákup podle receptů z Cookidoo (Thermomix)

Spouští se, kdykoli chce rodina nakoupit podle receptu nebo na jídlo: „Nákup na recepty: zelňačka, guláš, svíčková“, „chci nakoupit na svíčkovou“, „suroviny na guláš“. Názvy jsou oddělené čárkou nebo středníkem. Pořadí je pevné a nic se nevynechává:
**výběr receptu a počtu lidí → co máte doma → zápis na seznam.**
Rodina musí vždy vidět odkaz na recept a sama potvrdit, která verze to je; nikdy nevybírej recept za ni.

1. **Najdi kandidáty.** Pro každý název hledej recepty na Cookidoo: WebSearch s dotazem `"<název>" site:cookidoo.cz` (a když nic, `<název> cookidoo recept`). Ber jen stránky receptů ve tvaru `https://cookidoo.cz/recipes/recipe/cs/r<číslo>` (nebo jiné národní Cookidoo, když český není). Pomoci může i sekce „Mohlo by se vám také líbit“ na jiném receptu. Vyhledávací stránka samotného Cookidoo se nedá přečíst (je prázdná), nepoužívej ji. Když rodina pošle vlastní odkaz na recept, ber ten.
2. **Ukaž výběr s odkazy a nech vybrat.** Nejdřív ve zprávě vypiš pro každý název kandidáty (nejvýš 3 na název), každý s **klikacím odkazem**, a kde to stránka uvádí: počet porcí, celkový čas, hodnocení a počet hodnocení. Např.:
   „Zelňačka – 4 porce, 25 min, 4,5 ★ (562) – https://cookidoo.cz/recipes/recipe/cs/r52547“
   Když k názvu nic nenajdeš, napiš to a popros o odkaz z Cookidoo (v aplikaci Cookidoo jde recept sdílet a zkopírovat odkaz). Když se nenajde přesně hledané jídlo (např. klasická svíčková na smetaně), napiš to a nabídni nejbližší nalezené verze.
   Pak jedno okno výběru:
   - pro každé jídlo otázka „Kterou <jídlo>?“ s nalezenými verzemi jako volbami (krátký název, v popisu porce a čas) a poslední volbou „Jiný recept – pošlu odkaz“; i jednu nalezenou verzi nech potvrdit,
   - otázka „Pro kolik lidí vaříte?“ jako číselná volba 1–10, předvoleno 3 (kde chat číselnou volbu nemá, volby 2, 3, 4, 6; 3 jako doporučená).
   Když je jídel víc než 3, rozděl výběr do více oken. Suroviny nečti, dokud rodina recepty nepotvrdí.
3. **Přečti suroviny a zeptej se, co máte doma.**
   - WebFetch každé potvrzené stránky: název, počet porcí a úplný seznam surovin s množstvím přesně podle stránky. Když WebFetch hlásí uloženou (starší) kopii, napiš to. Když stránka suroviny neukáže (recept jen pro přihlášené), řekni to a popros, ať suroviny zkopíruje z Cookidoo.
   - Přepočítej množství na zvolený počet lidí poměrem „lidé / porce receptu“ (recept na 2 porce pro 4 lidi = ×2); kusy zaokrouhli nahoru. Stejné suroviny z více receptů slouč a sečti. Množství v lžících, lžičkách, špetkách nebo „dle chuti“ na gramy nepřepočítávej: koření a zásoby patří mezi „nejspíš máte doma“, ostatní (např. 2 lžíce smetany, 1 lžíce hořčice) zapiš bez množství.
   - Přečti seznam Na nákup. Ve zprávě ukaž sečtený seznam surovin po skupinách (maso a uzeniny, zelenina a ovoce, mléčné, ostatní) s množstvím a receptem; u toho, co už na seznamu je, napiš „už na seznamu“. Zvlášť jedním řádkem vypiš „nejspíš máte doma, proto nenabízím“: sůl, pepř, cukr, olej, hladká/polohrubá mouka, sušené koření (paprika, kmín, nové koření, bobkový list, majoránka); vodu vůbec neuváděj.
   - Pak okno výběru s vícenásobným výběrem **„Co z toho už máte doma?“** (popis: „Zaškrtněte, co máte. Ostatní zapíšu na nákup.“): suroviny po skupinách, nejvýš 4 v otázce (víc otázek v jednom okně, víc oken, když je třeba), v popisu volby množství a recept. Nezaškrtnout nic znamená koupit všechno. Co už je na seznamu, a domácí zásoby do voleb nedávej; pod okno napiš „Kdyby vám něco ze zásob chybělo, napište to.“ Dál pokračuj až po odpovědi.
4. **Zapiš na seznam** všechno, co doma nemají, podle části „Zápis na seznam Na nákup“: `note` = „<přepočtené množství> · <název receptu>“ (u sloučených „· Zelňačka, Guláš“).

## 2b. Nákup podle přílohy (seznam, tabulka, recept, PDF, fotka)

Spouští se, když rodina přiloží soubor nebo fotku a napíše např. „nákup podle přílohy“, „kup, co je v tomhle“.

1. **Přečti přílohu** (text, Excel, Word, PDF i fotku) a vypiš z ní položky s množstvím. Nic nedoplňuj, ber jen to, co v ní je; nečitelné místo označ.
2. **Je to recept** (s porcemi a surovinami): zeptej se výběrem „Pro kolik lidí vaříte?“ (1–10, předvoleno 3), přepočítej množství a dál jako v části 2 od kroku 3 („Co z toho už máte doma?“, zápis). V `note` místo receptu název receptu nebo souboru.
3. **Je to nákupní seznam:** neptej se na nic a zapiš všechno podle části „Zápis na seznam Na nákup“, v `note` za „ · “ název souboru.

Na stránce je také tlačítko „Nahrát soubor“ (text, Excel, Word, fotka); PDF tam nejde, to patří sem do chatu.

## 3. „Co je v akci?“ / „co doporučíš?“ (potřebuje Kosik MCP)

1. Zjisti, co kupujeme: `get_frequent_products` (`limit_orders: 20`, `min_purchase_count: 1`, `top_n: 40`); když vrátí málo, `get_order_history` a `get_order_detail` posledních 1–3 objednávek.
2. Z kupovaného zboží udělej 5–10 hledaných slov a projdi je `search` s `price_type: "ACTION"`. Fulltext vrací i nesouvisející zboží; ber jen to, co odpovídá druhu, který kupujeme.
3. Původní cenu a slevu v % Košík MCP neuvádí a web Košíku nečti (Marek 8. 12. 2026: všechno jen přes MCP server). Slevu proti běžné ceně počítá rodinná stránka z historie cen (Akce a Výrazné slevy dne, https://claude.ai/artifact/Ei1LSX2h3KrdSiB9i7wzPf#akce).
4. Vypiš nejvýš 8 položek: název, dnešní cena, proč („kupujete pravidelně“, „multikup od 2 ks: 79,90 Kč/ks“). Procento slevy neuváděj. Pak výběr „Co z toho dát na nákup?“ (vícenásobný) a vybrané zapiš na seznam s konkrétním zbožím: `{text: krátký název druhu, search, note: "akce · <důvod>", qty, at, product: {id, name, price, image}, auto: true, why: {by: "claude", at, text: důvod}}`.

## 4. „Doplň obvyklý nákup“ / „jako minule“ (potřebuje Kosik MCP)

`get_frequent_products`, případně detail poslední objednávky. Ukaž seznam s počty z minula a výběr „Co z toho vynechat?“ (vícenásobný; víc než 4 položky rozděl do více otázek). Ostatní zapiš na seznam s konkrétním zbožím jako v části 3 (`note`: „jako minule“, `qty` = počet z minula).

## 5. „Jak dopadla reklamace?“ (potřebuje Kosik MCP)

Reklamace se podávají a řeší na kosik.cz nebo v aplikaci Košík, ne tady (Marek 8. 12. 2026). Ty jen řekneš stav.

1. `get_complaint_status` bez `orderId` (projde 5 posledních objednávek a vrátí jen ty s reklamací); když rodina míní konkrétní objednávku, s jejím `orderId` z `get_order_history`.
2. Odpověz krátce za každou reklamaci: kdy byla podána, stav (`pending` = vyřizuje se, `confirmed` = schválena, `denied` = zamítnuta) a kolik se vrátilo v kreditech; u objednávky, kterou ještě jde reklamovat, do kdy (`complaintDeadline`). Když reklamace žádná není, řekni to jednou větou. Důvod zamítnutí ani zůstatek kreditu Košík přes konektor nevrací; když se na ně rodina ptá, řekni to a odkaž na kosik.cz.
3. Když chtějí reklamaci podat nebo dořešit, nepodávej ji (nevolej `create_complaint`) a dej odkaz na návod Košíku https://www.kosik.cz/stranky/online-reklamace: online reklamace je v profilu Nákupy u objednávky, tlačítko Reklamovat (podle nápovědy Košíku do 72 hodin od doručení). Stav reklamací ukazuje i rodinná stránka (karta Reklamace v Pro vás).

## 6. Otázky na podmínky Košíku (potřebuje Kosik MCP)

Na otázky, jak Košík funguje (doprava, reklamace a vrácení peněz, vratné obaly, tašky, multikup, platba a kredity, věrnostní kluby, Košík Plus…), odpovídej z nápovědy Košíku přes `get_faq`, ne z paměti a ne z webu:

1. `get_faq` s `query` (1–2 slova z otázky, např. „reklamace“, „vratné“, „tašky“); když nic, `get_faq` s `list_sections: true` a pak s `section` nejbližšího oddílu.
2. Odpověz krátce vlastními slovy podle nalezené odpovědi a uveď oddíl nápovědy („podle nápovědy Košíku, oddíl Doručení“). Odkazy uváděj jen ty, které v odpovědi jsou.
3. Když odpověď v nápovědě není, řekni to a dej zákaznickou linku z nápovědy (oddíl Kontakt); nic si nedomýšlej.

Když nástroje Kosik MCP pro části 3 až 6 chybí, řekni jednou větou, že je potřeba připojit konektor Kosik MCP v nastavení konektorů v Claude (adresa https://mcp.kosik.cz/mcp/). Části 1, 2 a 2b ho nepotřebují.

## Pravidla

- Nikdy nevolej `add_to_cart`: nic nepřidávej do košíku a nic z něj neodebírej. Všechno jde na seznam Na nákup.
- Reklamace nepodávej (`create_complaint` nevolej), jen říkej jejich stav (část 5).
- Zboží k věcem ze seznamu nevybírej a ceny nepočítej; to dělá stránka (výjimka: části 3 a 4, kde rodina vybírá konkrétní zboží sama).
- U receptů vždy uveď odkaz na každý recept a nech rodinu vybrat verzi; suroviny čti až po potvrzení; pak se zeptej, co mají doma.
- Objednávku nedokončuj a v pokladně nic neměň (termín, platba, poplatky, spropitné, kredit, slevové kódy). Na „objednej“ nebo „dokonči objednávku“ odpověz jednou větou, že objednávku dokončíte v aplikaci Košík nebo na kosik.cz, a odkaž na seznam Na nákup.
- Nevymýšlej ceny, dostupnost, suroviny ani odkazy; ber je jen z odpovědí nástrojů a z přečtených stránek. Odhad vždy označ jako odhad.