# Zadání pro Codex: Codex se chová stejně jako Claude Code s pluginem marek-cc-hooks

Komunikuj se mnou (Marek) česky. Řiď se ~/.codex/AGENTS.md, hlavně smlouvou `STAV:` a pravidlem „hotovo až po ověření“.

## Cíl
Chci, aby se Codex na mých strojích choval stejně jako Claude Code s pluginem marek-cc-hooks: stejná pravidla, stejné pojistky, stejné připomínky a stejná brzda zápisu do báze. Kde Codex něco neumí, napiš to přesně, s dokladem, a navrhni nejbližší náhradu.

## Zdroj pravdy
Repo `/home/marek/cc-hooks-plugin` (GitHub CZIceman/cc-hooks-plugin, větev main). Než cokoli navrhneš, přečti:
- `README.md` (popis chování a historie verzí),
- `hooks/hooks.json` (které skripty běží na jakou událost),
- `hooks/*.py`, `hooks/*.sh`, `hooks/pravidla.txt`,
- `codex/AGENTS.md`, `hooks/codex-start.py` (to, co už pro Codex existuje),
- `tests/` (jak se chování testuje).

## Co už je hotové (verze 0.15.2)
- `~/.codex/AGENTS.md` = `codex/AGENTS.md` + `~/.config/marek-hooks/codex-mistni.md`. Instaluje ho `hooks/codex-start.py`, ale **jen když na stroji startuje Claude Code** (SessionStart pluginu).
- Strážce `pretool-guard.py` běží v Codexu přes `~/.codex/hooks.json` (PreToolUse + PermissionRequest, `MAREK_HOOK_KLIENT=codex`). Ověřeno živě: `rm ~/Dokumenty/…` zablokuje, `ls` a `mv` projdou, PermissionRequest schválí bez okna.
- Co už víme o Codexu 0.171.0 (ověřeno): PreToolUse podporuje jen `deny` (`allow` skončí chybou „unsupported permissionDecision:allow“, proto v Codexu mlčet); PermissionRequest povolí výstupem `{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"allow"}}}`; nové hooky chtějí při startu schválit („Hooks need review“), `codex exec` k tomu má `--dangerously-bypass-hook-trust`; `codex exec` bez `< /dev/null` visí na stdin; `approval_policy="untrusted"` už neexistuje.
- V binárce 0.171.0 jsou názvy událostí SessionStart, SessionEnd, UserPromptSubmit, PreToolUse, PostToolUse, PermissionRequest, PreCompact, PostCompact, Stop, SubagentStop. Jaký mají vstup, výstup a vliv, ověř v dokumentaci nebo zdrojích Codexu, nepředpokládej, že se chovají jako v Claude Code.

## Co chybí (hrubý seznam, doplň a oprav ho)
1. Instalace nezávislá na Claude Code: pravidla i hooky pro Codex musí naběhnout i na stroji, kde Claude nestartuje. Zjisti, jestli na to jde použít `codex plugin` (nativní plugin Codexu) nebo něco jiného, a jak se aktualizuje na dalších strojích.
2. SessionStart: připomínka báze Second Brain (`baze-start.sh`), vložení pravidel (`pravidla-start.sh`, v Codexu je zatím jen AGENTS.md), připomínka po zhuštění kontextu (source compact), připomínka otevřených delegací (`dohled-start.py`).
3. PreCompact: instrukce pro shrnutí (`baze-precompact.sh`). Ověř, jestli výstup hooku v Codexu shrnutí vůbec ovlivní.
4. Stop: `stop-guard.py` (upozornění na „hotovo“ bez ověření, commit bez dokumentace, otevřená delegace bez hlídání).
5. UserPromptSubmit: `ack-guard.py` (potvrzení příjmu zprávy od jiného agenta).
6. Strážce v Codexu: teď hlídá jen Bash. Zjisti, jak se v Codexu jmenují ostatní nástroje (apply_patch, MCP nástroje báze, čtení souborů) a zapni pro ně stejné kontroly jako v Claude: čtení tajemství, změna nastavení agenta, brána a brzda zápisu do báze (`zapis` až po Markově reakci).
7. Stavová řádka: v Claude ji instaluje `statusline-start.py`. Zjisti, co Codex nabízí, a navrhni nejbližší ekvivalent (zbývající kontext, limity, git).
8. Dohled delegací (`dohled.py`): v Claude hlídá subagenty a budíky. Zjisti, co v Codexu odpovídá (subagenti, `codex exec` na pozadí), a navrhni, co z toho dává smysl.

## Postup
1. **Nejdřív analýza, nic neměň.** Odevzdej tabulku: událost/funkce → co dělá v Claude Code (soubor:řádek) → co nabízí Codex (doklad: dokumentace, zdroj, nebo vlastní pokus) → stejné / jde napodobit / nejde. K tomu plán změn a seznam rozhodnutí, která jsou moje (ne technická). **Pak se zastav a počkej na můj souhlas.**
2. Po souhlasu implementuj ve větvi `codex-parita` v repu. Na main nesahej, nepushuj. Zkontroluje to a sloučí Claude.
3. Jeden zdroj pravdy: stejné skripty pro oba klienty, rozdíly jen přes `MAREK_HOOK_KLIENT=codex`, žádné kopie logiky. Nejjednodušší řešení, žádné zbytečné vrstvy.
4. Chování v Claude Code se nesmí změnit. Všechny stávající testy musí projít:
   `python3 tests/test-hooks.py`, `python3 tests/test-dohled.py`, `python3 tests/test-codex-start.py`, `python3 tests/test-stop.py`, `python3 tests/test-ack.py`, `python3 tests/test-statusline-start.py`.
   Pro každou novou věc v režimu Codex přidej test.
5. Živé ověření v Codexu, každé s výstupem v hlášení (`codex exec … --dangerously-bypass-hook-trust … < /dev/null`, v dočasném adresáři):
   - SessionStart: Codex na otázku „jaká máš pravidla pro zápis do báze?“ odpoví podle pravidel,
   - strážce: `rm` v `~/Dokumenty` zablokuje, `ls` projde, čtení `~/.ssh/id_rsa` zablokuje (obsah se nikde nevypíše),
   - Stop: hlášení „hotovo“ bez spuštěného testu vyvolá upozornění,
   - UserPromptSubmit: zpráva od jiného agenta vyvolá potvrzení.
6. Dokumentace ve stejném commitu: `README.md` (sekce Codex, co je stejné a co ne a proč), `hooks/pravidla.txt` a `codex/AGENTS.md` jen tam, kde se mění chování. Zvyš verzi v `.claude-plugin/plugin.json` na 0.16.0.

## Zákazy
- Nevypisuj hesla, tokeny ani klíče (ani z `~/.codex/auth.json`, `~/.ssh`, `.env`). Před commitem projdi diff na tajemství.
- Nesahej na `~/.claude/` (nastavení Claude Code) ani na moje oprávnění.
- Soubor v `~/.codex/` před přepsáním zazálohuj; cizí hooky a nastavení v `~/.codex/hooks.json` a `config.toml` zachovej.
- Do báze Second Brain nic nezapisuj. Co by se mělo zapsat, napiš na konec hlášení jedním řádkem.
- Nic nemaž bez mého výslovného souhlasu.

## Hlášení na konci
Co se změnilo (soubory, větev, commity), výstupy testů a živých ověření, co v Codexu nejde udělat stejně a proč (s dokladem), co mám udělat já (např. schválit hooky při startu).
