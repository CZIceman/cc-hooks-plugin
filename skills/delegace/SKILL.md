---
name: delegace
description: Předání práce Codexu, OpenCode nebo Antigravity a křížová kontrola jiným modelem – celé příkazy, výběr modelu ze seznamu, pojmenované relace, ke kterým se Marek může připojit, a úklid. Použij vždy, než zadáš práci agentovi mimo Claude (codex exec, opencode run, agy -p) nebo pustíš křížovou kontrolu.
---

# Delegace mimo Claude: Codex, OpenCode, Antigravity

Kdy a komu práci dát, kdo vybírá model a co se ven posílat nesmí, říkají pravidla („Claude, Codex a ChatGPT“). Tady je, jak na to. Každé kolo pouštěj jako příkaz na pozadí: po odpovědi skončí a Claude Code tě probudí. Výsledek před předložením Markovi zkontroluj sám (diff, test).

## Model

- **Codex:** dostupné modely jsou v `~/.codex/models_cache.json` (pole `slug`, tvar `gpt-<verze>-<rodina>`); vyber nejvyšší verzi dané rodiny (Astra, Sol).
- **Antigravity:** `agy models` (např. `gemini-4-hydrogen-medium`, `gemini-4-neon-high`, `gemini-4-carbon-high`); kvóta `agy usage`.

## Relace, ke které se Marek může připojit

Jméno má tvar `ses_claude_<session>_<úkol>` (např. `ses_claude_studio_velikost`); uveď ho v HANDOFF a v hlášení. Relaci zakládej sám, nečekej na Marka.

### Codex
- Založení: `codex exec --skip-git-repo-check -C <adresář> -m <model> -c model_reasoning_effort=<effort> --json "<zadání>" < /dev/null` (bez `< /dev/null` čeká na vstup). ID relace je v řádku `thread.started`, pole `thread_id`.
- Jméno: `(printf '%s\n' '{"id":1,"method":"initialize","params":{"clientInfo":{"name":"claude","version":"1"}}}' '{"method":"initialized"}' '{"id":2,"method":"thread/name/set","params":{"threadId":"<ID>","name":"<jméno>"}}'; sleep 5) | timeout 15 codex app-server`
- Další kolo: `codex exec resume --skip-git-repo-check -m <model> -c model_reasoning_effort=<effort> --json <jméno> "<zpráva>" < /dev/null`
- Jednorázový běh bez relace: `codex exec -C <adresář> -m <model> -c model_reasoning_effort=<effort> --dangerously-bypass-approvals-and-sandbox --dangerously-bypass-hook-trust -o <soubor s posledním hlášením> "<zadání>" < /dev/null`. `--dangerously-bypass-hook-trust` zajistí, že i bez schválení hooků běží strážce marek-cc-hooks a Codex nesmaže nic nevratně.
- Marek: `codex resume --all --include-non-interactive` (seznam i s relacemi od Clauda), `codex resume <jméno>` (připojení).

### OpenCode (lokální model na Chytrolinu)
- První kolo: `opencode run --format json -m <model> --session <jméno> --title "<popis>" "<zadání>" < /dev/null`, další kolo totéž bez `--title`.
- Rozhodují strojové testy a krátký diff. Kód po něm sám nepřepisuj: při selhání mu vrať výstup testů, a když to nestačí, řekni Markovi, že se úloha nehodí.
- Marek: `opencode session list` ve složce, kde relace vznikla (v hlášení ji uveď), `opencode --session <jméno>` (připojení).
- Postup a pasti: báze `znalosti/ai/opencode-chytrolin-kodovani-lokalnim-modelem.md`.

### Antigravity
- V adresáři práce: `agy -p "<zadání>" --model <slug> --output-format json < /dev/null`; další kolo s `--conversation <conversation_id>` z výstupu.
- Modely a podmínky: báze `znalosti/ai/antigravity-modely-a-pouziti.md`.

## Zadání

Napiš ho napoprvé úplně: cíl, podle čeho agent pozná hotovo (soubor, číslo, stav) a co smí udělat sám, když narazí na chybu. Kód a data dostat smí (Antigravity jen méně důležitá), hesla, tokeny ani klíče nikdy.

## Křížová kontrola

1. Model: Codex s nejnovější Astrou, effort `high` (nebo jiná rodina, např. Neon v Antigravity, podle pravidel a dohody o agentech).
2. Pošli diff nebo závěr se zdrojovými daty, ale **bez svého zdůvodnění**, a zadání „najdi chyby a ke každé doklad“.
3. Každý nález ověř (test, výpočet) a Markovi ukaž, co kontrola našla a co z toho platí. U neshody v důležité věci nerozhoduj sám, předlož Markovi oba názory.

## Úklid

Po skončení práce zkušební a nepotřebné relace smaž: `codex delete --force <ID>`, `opencode session delete <jméno>`. Ověř `ps`, že po delegaci nic neběží.
