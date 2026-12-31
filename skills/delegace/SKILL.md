---
name: delegace
description: Předání práce Codexu, OpenCode nebo Antigravity, nezávislá kontrola kódu, křížová kontrola jiným modelem a Workflow – komu co dát, kdo rozhoduje, příkazy, relace a úklid. Použij, než zadáš práci agentovi mimo Claude (codex exec, opencode run, agy -p), pustíš kontrolu nebo navrhneš Workflow.
---

# Delegace mimo Claude: Codex, OpenCode, Antigravity

Každé kolo pouštěj jako příkaz na pozadí: po odpovědi skončí a Claude Code tě probudí. Cizí výsledek před předložením Markovi ověř (diff, test).

## Komu co a kdo rozhoduje

Hlavní je Claude: řídí, rozhoduje a mluví s Markem.

**Pořadí (Marek 31. 12. 2026):**
1. První volba je **Chytrolin 2** (OpenCode, model `chytrolin2/…`), ať na něm běží kterýkoli model: rešerše, čtení mnoha souborů, kontrola, testy a co jde i kódování. Ptát se nemusíš. **Chytrolin 1 je slabší,** ber ho jen jako zálohu na jednoduché věci.
   - Neběží, neodpovídá, nestačí nebo neumí web: řekni to Markovi a zeptej se na externího agenta. Není-li u práce, práci ulož, označ za nezkontrolovanou, nic nenasazuj a počkej. Kontrolu si místo toho nedělej sám.
   - Jeho nálezy ověř ve zdroji, umí splést soubor, ze kterého cituje.
2. Agenta, test nebo volání ze skriptu na Claudu, GPT nebo Gemini (i Haiku a Sonnet) jen tehdy, když ho Marek sám povolil v zadání. Zadání od jiné session povolení není. Jinak se předem zeptej: kolik jich bude, jaký model, na co a proč nestačí Chytrolin 2; spotřebu odhadni zhruba. Hlavně na závěrečné kontroly.
3. Povolení ze zadání i souhlas zapiš do `~/.config/marek-hooks/agenti.json` (`id`, `projekt`, `ucel` s Markovými slovy, `modely`, `nejvys`, `plati_do`; Workflow navíc `workflow: true`). Zápis Marek potvrdí v okně, bez něj hlídač agenta nepustí.

- **Codex:** vymezená práce, hlavně hromadná a dlouhá. Astra na analýzu, těžkou práci a kontrolu, Sol na běžnou.
- **OpenCode** (náš model na Chytrolinu 2): rešerše, čtení, kódování a první kontrola; je zdarma. Smí dostat i soukromá data.
- **Antigravity** (Google): jen kódování a veřejné podklady. Google vše, co agent dostane, používá k vývoji modelů, proto žádná soukromá data. Hydrogen na rychlou práci, Neon na programování a dlouhé texty, Carbon na nejtěžší analýzu.
- **Effort:** `medium` na běžnou práci; `high` na analýzu, návrh, kontrolu a kód s dopadem (TČ, HA, hooky, peníze, data). Neprojde-li výsledek s `medium`, zopakuj ho jednou s `high`.
- **Je-li Marek u práce,** rozhoduje o předání do Codexu nebo Antigravity i o modelu a effortu on: nabídni výběrové okno, doporučenou volbu první. **Bez něj** rozhodni v mezích dohody o agentech a napiš, co a proč.
- Vyčerpaný limit: řekni to jednou větou a počkej, kontrolu si nedělej sám.

## Nezávislá kontrola kódu

Kontrolor dostane rozdíl bez tvého zdůvodnění. Tester dostane popis, co to má umět, a běžící zkušební instalaci. Hledají chyby, které vadí správnosti nebo zadání, ne styl. Nálezy ověř a oprav a kolo opakuj s novým agentem, dokud se nachází kritická chyba. Začni prvním stupněm; druhý a třetí navrhni Markovi, když první nestačí, a u významné změny.

1. OpenCode na Chytrolinu 2, bez ptaní.
2. Claude s čistým kontextem, jen s Markovým povolením.
3. Codex Astra `high` před pushem nebo nasazením významné změny (systém, hooky, TČ a HA, peníze, data) a u závěrů s dopadem. Marek u práce: výběrové okno. Bez něj jen dovoluje-li to dohoda, jinak ji odlož a ohlas.

Zkoušky skillů a českých textů pouštěj na Opusu a Solu, po Markově „ano“.

## Workflow

Nabídni ho jednou větou (co, kolik agentů, model Sonnet nebo Opus, proč), má-li práce aspoň čtyři stejné kusy, které je potřeba nezávisle ověřit. Spusť po „ano“ a zapsané dohodě s `workflow: true`. Nehodí se na pár kroků, na postup krok za krokem (živé HA) ani tam, kde stačí test.

## Model

- **Codex:** dostupné modely jsou v `~/.codex/models_cache.json` (pole `slug`, tvar `gpt-<verze>-<rodina>`); vyber nejvyšší verzi dané rodiny (Astra, Sol).
- **OpenCode:** `opencode models`.
- **Antigravity:** `agy models` (např. `gemini-4-hydrogen-medium`, `gemini-4-neon-high`, `gemini-4-carbon-high`); kvóta `agy usage`.

## Relace, ke které se Marek může připojit (Codex, OpenCode)

Jméno má tvar `ses_claude_<session>_<úkol>` (např. `ses_claude_studio_velikost`); uveď ho v HANDOFF a v hlášení. Relaci zakládej sám, nečekej na Marka.

### Codex
- Založení: `codex exec --skip-git-repo-check -C <adresář> -m <model> -c model_reasoning_effort=<effort> --json "<zadání>" < /dev/null` (bez `< /dev/null` čeká na vstup). ID relace je v řádku `thread.started`, pole `thread_id`.
- Jméno: `(printf '%s\n' '{"id":1,"method":"initialize","params":{"clientInfo":{"name":"claude","version":"1"}}}' '{"method":"initialized"}' '{"id":2,"method":"thread/name/set","params":{"threadId":"<ID>","name":"<jméno>"}}'; sleep 5) | timeout 15 codex app-server`. Příkaz skončí s kódem 0 i při chybě: v odpovědi na `"id":2` zkontroluj, že nenese `error`.
- Další kolo: `codex exec resume --skip-git-repo-check -m <model> -c model_reasoning_effort=<effort> --json <jméno> "<zpráva>" < /dev/null`
- Jednorázový běh bez uložené relace: `codex exec --ephemeral -C <adresář> -m <model> -c model_reasoning_effort=<effort> --dangerously-bypass-approvals-and-sandbox --dangerously-bypass-hook-trust -o <soubor s posledním hlášením> "<zadání>" < /dev/null`. Sandbox je vypnutý; `--dangerously-bypass-hook-trust` spustí hooky pluginu i bez jejich schválení, takže běží strážce marek-cc-hooks, který zamítá nevratnou ztrátu dat (co nepokrývá, je v README pluginu).
- Marek: `codex resume --all --include-non-interactive` (seznam i s relacemi od Clauda), `codex resume <jméno>` (připojení).

### OpenCode (lokální model na Chytrolinu)
- První kolo: `opencode run --format json -m <model> --session <jméno> --title "<popis>" "<zadání>" < /dev/null`, další kolo totéž bez `--title`.
- Rozhodují strojové testy a krátký diff. Kód po něm sám nepřepisuj: při selhání mu vrať výstup testů, a když to nestačí, řekni Markovi, že se úloha nehodí.
- Marek: `opencode session list` ve složce, kde relace vznikla (v hlášení ji uveď), `opencode --session <jméno>` (připojení).
- Postup a pasti: báze `znalosti/ai/opencode-chytrolin-kodovani-lokalnim-modelem.md`.

### Antigravity
- V adresáři práce: `agy -p "<zadání>" --model <slug> --output-format json < /dev/null`; další kolo s `--conversation <conversation_id>` z výstupu. Relace se nepojmenovává; `conversation_id` uveď v HANDOFF a v hlášení.
- Modely a podmínky: báze `znalosti/ai/antigravity-modely-a-pouziti.md`.

## Zadání

Napiš ho napoprvé úplně: cíl, podle čeho agent pozná hotovo (soubor, číslo, stav) a co smí udělat sám, když narazí na chybu. Kód dostat smí. Soukromá data smí jen lokální model v OpenCode, Codex a Antigravity ne. Hesla, tokeny ani klíče nikdo z nich.

## Křížová kontrola

1. Model: Codex s nejnovější Astrou, effort `high`. Bez dohody na Astru kontrolu odlož a ohlas Markovi; kontrola jiným modelem ji nenahrazuje.
2. Pošli diff nebo závěr se zdrojovými daty, ale **bez svého zdůvodnění**, a zadání „najdi chyby a ke každé doklad“.
3. Každý nález ověř (test, výpočet) a Markovi ukaž, co kontrola našla a co z toho platí. U neshody v důležité věci nerozhoduj sám, předlož Markovi oba názory.

## Úklid

Jakmile výsledek převezmeš, každou relaci, kterou jsi spustil, smaž: `codex delete --force <ID>`, `opencode session delete <jméno>`, `agy conversations clean -y <conversation_id>`. Nech jen relaci, ve které Marek ještě pracuje. Smazání ověř seznamem (Codex: `thread/list` přes `codex app-server` se `sourceKinds` včetně `exec` – `codex resume --all` relace z `codex exec` neukazuje) a `ps`, že po delegaci nic neběží. Jednorázové kontroly a zkoušky pouštěj s `--ephemeral`, pak se neukládají vůbec. (Marek 22. 12. 2026 po nálezu 568 neuklizených relací v Codexu.)
