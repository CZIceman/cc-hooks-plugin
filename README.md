# marek-cc-hooks — přenosné Claude Code hooky

Plugin, který nese hooky používané napříč projekty, aby se **nemusely ručně
nastavovat na každém novém stroji**. Distribuce jde přes účet claude.ai: když je
plugin v účtu povolený, synchronizuje se na každý stroj, kde běží Claude Code.

## Co je uvnitř

Hooky nesou znalostní bázi Second Brain a **globální pravidla pro všechny projekty**
(od 0.4.0; Marek 1. 10. 2026 zrušil dřívější pravidlo „hooky jen o bázi“). Pravidla jsou
v souboru `hooks/pravidla.txt`, to je jediný zdroj pravdy. Plugin `CLAUDE.md` dodat nemůže
(Plugin manifest reference: „A `CLAUDE.md` at the plugin root isn't loaded as context“)
a `~/.claude/CLAUDE.md` se přes účet nesynchronizuje, proto jdou pravidla hookem.

| Hook | Událost | Co dělá |
|---|---|---|
| `baze-start.sh` | `SessionStart` | připomene bázi: než se začne cokoli řešit, nejdřív `pravidla` a `hledej` (levné, možná jsme to už řešili nebo víme, co nefunguje); výsledek nejdřív předložit Markovi, do báze zapisovat až po jeho reakci, jednou za téma (od 0.10.0) |
| `pravidla-start.sh` | `SessionStart` | od 0.22.0 zapíše `pravidla.txt` do `~/.claude/rules/marek-cc-hooks.md` (Claude Code ho načte celý, i subagentům a po zhuštění) a `codex/AGENTS.md` do `~/.codex/AGENTS.md`, je-li Codex; dřív vkládal do kontextu obsah `pravidla.txt` (komunikace česky, dokumentace průběžně, nevymýšlej si, hotovo až po ověření, nejdřív výsledek a pak zápis do báze, samostatná práce a co čeká na Markovo „ano“ (od 0.20.1), git, utrácení a volby, citlivé údaje, dílna); běží při startu, obnově i po zhuštění kontextu (bez matcheru); od 0.13.0 po zhuštění (`source` `compact`) přidá připomínku: přečíst stavový soubor, ověřit delegace a budíky, pokračovat bez dotazů |
| `baze-precompact.sh` | `PreCompact` | od 0.13.0 **instrukce pro shrnutí** (stdout PreCompact čte model, který píše shrnutí): zadání Marka doslova, jeho rozhodnutí, hotovo/zbývá/další krok, běžící delegace a budíky s ID, cesta ke stavovému souboru, slepé uličky, co čeká na zápis do báze. Neblokuje (viz „Od 0.13.0“) |
| `pretool-guard.py` | `PreToolUse` | **jediný strážce: okno oprávnění (`ask`) jen na nevratnou ztrátu dat, čtení tajemství a změnu nastavení Claude, ostatní výslovně povolí (`allow`)** (od 0.11.0, viz níže), brána báze a brzda zápisu do báze (od 0.10.0); od 0.12.0 zamítne `Agent` v popředí a dlouhé `SendMessage` jiné session bez štítků `HOTOVO:` a `PŘI CHYBĚ:` (dohled, viz níže; smlouva u `Agent` a brána báze u Claude od 0.20.0 zrušené); od 0.18.0 dohoda o agentech: agent bez modelu nebo s drahým modelem mimo dohodu `deny`, nikdy okno (viz níže) Od 0.19.0 okno jen když je Marek u práce (poslední zpráva do 10 min), jinak hned `deny`. |
| `stop-guard.py` | `Stop` | po odpovědi upozorní na „hotovo“ bez příkazu/testu a na `git commit` bez dotčené dokumentace projektu (od 0.10.0; `MAREK_STOP_MODE=block` by blokoval); od 0.12.0 **vždy zablokuje, když je otevřená delegace a žádný naplánovaný budík**; od 0.20.0 jen u zadání jiné session (subagenty a příkazy na pozadí hlídá Claude Code) (modul `dohled.py`, vypínač `MAREK_DOHLED=off`) |
| `dohled-start.py` | `SessionStart` | od 0.12.0: při `resume` a `compact` vypíše otevřené delegace z minula (odvozené z přepisu session), ať je šéf před pokračováním ověří; od 0.20.0 při `resume` u zadání jiné session připomene nový budík (restart staré zrušil) |
| `ack-guard.py` | `UserPromptSubmit` | od 0.7.0: pozná zprávu od jiného agenta a agentovi vloží pokyn odpovědět odesílateli `[ACK] Přijato HH:MM`; nepotvrzuje potvrzení (bez smyčky); formát příchozí zprávy je zatím předpoklad (viz níže) |
| `agy-guard.py` | Antigravity `PreToolUse` | od 0.24.0: převodník pro Antigravity CLI (`agy`); vstup (`toolCall.name`, `toolCall.args`) přeloží do tvaru Claude Code, zavolá `pretool-guard.py` a rozhodnutí vrátí jako `{"decision", "reason"}`; riziko vždy `deny` s radou (viz [Antigravity](#od-0240-antigravity-cli-agy-marek-13-12-2026)) |
| `hermes-guard.py` | Hermes Agent `pre_tool_call` | převodník pro Hermes (24. 12. 2026): přeloží vstup, zavolá `pretool-guard.py`, `ask` i `deny` vrátí jako zákaz; selže-li strážce, akci zamítne. Hermes má repo připojené jen ke čtení, zapojení je v `~/ai-agents/claude/hermes` |
| `statusline-start.py` | `SessionStart` | od 0.9.0: nainstaluje stavovou řádku (`statusline/statusline.py`) do `~/.claude/marek-statusline/` a doplní `statusLine` do `~/.claude/settings.json` (pravidla viz „Stavová řádka“); nic nevypisuje, vždy `exit 0`; `MAREK_STATUSLINE=0` ho vypne |

Tři původní hooky jen vypíšou text (stdout jde do kontextu), vždy `exit 0`. Hooky od 0.6.0 text vkládají jen jako důvod rozhodnutí nebo kontext; při chybě skriptu akce pokračuje (`exit 0` bez výstupu).

## Stavová řádka (`statusline/`)

Skript `statusline/statusline.py` na stroje rozváží plugin hookem `statusline-start.py`
(od 0.9.0). Ukazuje, kolik práce ještě zbývá:

`Opus 5.5 · high │ ██░░░░░░░░ zbývá 78% │ ⧗ 12 min │ 5h zbývá 27% · 1:48 ⚠ dojde za 0:40 │ týden zbývá 69% · 2d 5h │ ~/ai-agents/claude │ master ±2 +1 ↑1 │ 📁 scratch`

| Segment | Zdroj (stdin JSON Claude Code) | Pravidlo |
|---|---|---|
| model a úsilí | `model.display_name`, `effort.level` | vždy, např. `Opus 5.5 · high` |
| kontext této session | `context_window.used_percentage` / `remaining_percentage` | pruh podle spotřeby, text „zbývá“; zelená < 50 %, žlutá < 80 %, jinak červená |
| cache | `prompt_cache.warm`, `ttl`, `expires_at` | jen teplá a do vypršení ≤ 15 min (ttl 5m: ≤ 2 min); pod 5 min červeně |
| 5h a týden | `rate_limits.five_hour` / `seven_day`: `used_percentage`, `resets_at` | zbývá % (> 50 zelená, > 20 žlutá, jinak červená) a čas do resetu; „⚠ dojde za …“, když by při dosavadním tempu v okně (used / uplynulý čas) limit došel před resetem; počítá se až po 10 min (5h) resp. 6 h (týden) okna |
| projekt | `workspace.project_dir` | `~/…`, klikací odkaz OSC 8 |
| git | `git status --porcelain -b` v `cwd` | větev, `🌿` v odděleném worktree, `±N` změněné, `+N` nesledované (žlutě), `↑N` neodeslané commity |
| odkládací složka | `scratchpad_dir` | jen když v ní něco je, klikací |

Chybějící pole segment vynechá, skript nikdy nespadne a nic nezapisuje. Tvar vstupu ověřen na
Claude Code 2.1.319 (`statusline/tests/vzorek-2.1.319.json`). Test:
`python3 statusline/tests/test-statusline.py`.

### Jak se na stroj dostane (`hooks/statusline-start.py`, `SessionStart`)

Plugin nemůže nastavit hlavní `statusLine` přes vlastní `settings.json`: podporuje jen
`agent` a `subagentStatusLine` (ověřeno v binárce Claude Code 2.1.319). Také cesta
synchronizovaného pluginu se mění s verzí. Proto hook při každém startu session:

1. Zkopíruje `statusline/statusline.py` z pluginu do `~/.claude/marek-statusline/statusline.py`
   (stálá cesta; atomicky, práva 0755; stejný obsah = nic neděláno).
2. Zajistí v `~/.claude/settings.json` záznam
   `{"type": "command", "command": "python3 ~/.claude/marek-statusline/statusline.py" (absolutní cesta), "refreshInterval": 30}`:
   - soubor chybí: vytvoří se jen s klíčem `statusLine`;
   - klíč `statusLine` chybí: doplní se;
   - `command` obsahuje `marek-statusline/statusline.py` nebo `cc-hooks-plugin/statusline/statusline.py`
     (naše starší ruční nasazení) a liší se od standardní hodnoty: nahradí se standardní hodnotou;
   - **cizí `statusLine` se nikdy nepřepíše**;
   - soubor není platný JSON nebo to není objekt: nic se nemění;
   - zapisuje se jen při změně, atomicky, s původními právy; ostatní klíče a jejich pořadí zůstanou.
3. `MAREK_STATUSLINE=0` v prostředí = hook nedělá nic.

Hook nikdy nic nevypíše na stdout (šlo by do kontextu) ani na stderr a vždy skončí `exit 0`; každá chyba je tichá.
Změna se projeví nejpozději v další **nové** session po aktualizaci pluginu (hook běží až při startu
session, která už nový plugin načetla). Test:
`python3 tests/test-statusline-start.py`.

Ruční zapnutí jen pro stroj bez pluginu (v `~/.claude/settings.json`, klon repa např. v `~/cc-hooks-plugin`):

```json
"statusLine": {"type": "command", "command": "python3 /home/marek/cc-hooks-plugin/statusline/statusline.py", "refreshInterval": 30}
```

`refreshInterval` překresluje řádku každých 30 s i bez nové zprávy (odpočty). Jeden běh trvá
~0,05 s.

## Instalace (jednou, ať se pak synchronizuje sama)

Přesná cesta k účtové synchronizaci závisí na tom, kde marketplace hostuje —
viz `INSTALACE.md`. Lokální ověření na tomto stroji:

```
claude plugin marketplace add /home/marek/cc-hooks-plugin
claude plugin install marek-cc-hooks@marek-hooks
```

## Pozor: pravidla nedržet i v lokálním CLAUDE.md

Když má stroj `~/.claude/CLAUDE.md` se stejným obsahem jako `pravidla.txt`, přijdou pravidla
dvakrát a vznikne druhá kopie, která se časem rozejde. Na strojích s pluginem ho zruš.
Změna znění = úprava `hooks/pravidla.txt`, verze, push a obnova marketplace v claude.ai.

## Pozor: dvojí spuštění

Když jsou hooky zároveň v `~/.claude/settings.json` nebo je plugin nainstalovaný
i lokálně (`plugin install`), spustí se **dvakrát**. Na strojích má běžet jen `@synced`.

## Offline

Plugin synchronizovaný přes účet se načítá online. Na stroji bez konektivity
se nově nenačte; už stažený zůstává. Naše stroje jsou online, ale je to důvod
nespoléhat na hook jako na jedinou pojistku.

## Vynucení (od 0.6.0, přepracováno 0.8.0)

Souhlas nehlídá model ani text: hook nezjistí, že uživatel řekl „ano“. Rizikovou akci proto vrací jako
`permissionDecision: "ask"` a souhlasem je okno oprávnění Claude Code. `ask` platí i proti pravidlu `allow`
a ve všech režimech oprávnění (default, acceptEdits, auto, dontAsk, bypassPermissions); ověřeno 16. 10. 2026
v Claude Code 2.1.300 přes `claude -p`. V režimu `auto` jsou okna z tohoto hooku prakticky jediná okna, která
uživatel vidí (měření 29. 10. 2026: 83 z 83 oken na notebooku za 15.–29. 10., 89 z 91 na pve 28. 10.).

### Od 0.8.0: okno jen tam, kde jde o data (rozhodnutí Marka, 29. 10. 2026)

0.6.0 a 0.7.0 hledaly rizikové slovo v celém textu příkazu, takže okno vyvolalo i `sudo -n true`, `mount | grep`,
`echo '== sudo pam'`, `chmod` uvnitř heredocu, `ssh -i ~/.ssh/klic` nebo `rm` ve složce projektu. Ze 83 oken na notebooku
by jich 0.7.0 vrátila 74. 0.8.0 jich ze stejných příkazů vrátí 3, a to skutečné mazání na NAS. Ze všech 912 volání Bash/Edit/Write
za stejné období jich vrátí 12 (mazání a přepis souborů na NAS, zápis do `tajne.txt`, čtení tajných souborů).

`pretool-guard.py` posuzuje jen to, co shell spustí: příkaz rozloží na jednoduché příkazy (`;`, `&&`, `|`, nový řádek,
`$( )`), těla heredoců přeskočí, řetězce zůstanou jedním slovem, rozbalí `sudo`, `timeout`, `env`, `xargs`, `bash -c '…'`,
dosadí jednoduchá přiřazení (`S=…; rm $S/x`) a sleduje `cd`. Kód skriptů (`python3 -c`, heredoc) nehodnotí.

### Od 0.11.0: plugin jediný strážce, okno jen na nevratnou ztrátu dat (rozhodnutí Marka, 18. 11. 2026)

Agenti běžící bez Marka (v noci) stáli na zbytečných oknech: mazání `__pycache__` a pomocných souborů v pracovním
adresáři agenta v kontejneru (`pct exec 900 … rm /srv/cfd/…`), v `/dev/shm`, v `~/.claude/jobs/<id>/tmp`, `sed -i` na souboru
v gitu. Vedle toho vyskakovala běžná okna Claude Code a projekty si ručně povolovaly příkazy v `settings.local.json`.
Marek: „vyřešit systémově a jednou provždy“. Přepočet na 129 uložených oknech (30. 10.–18. 11. 2026): 0.10.0 by jich
otevřela 74, 0.11.0 jich otevře 34 (vše skutečná data, klíče a nastavení: `/config/.storage` a skripty HA, NAS, Frigate,
skripty v domově mimo git, `~/.claude/settings.json`, `~/.ssh`). Nástroj přepočtu: přehrát `tool_input` a `cwd`
z přepisů session proti `hooks/pretool-guard.py`.

- **Co není rizikové, hook výslovně povolí** (`permissionDecision: "allow"`), takže se neukáže ani běžné okno Claude Code.
  Výjimka: `AskUserQuestion`, `ExitPlanMode`, `EnterPlanMode` (hook mlčí, ať allow neobejde dialog). Vypínač bez nové
  verze: `MAREK_HOOK_ALLOW=off` (chování jako 0.10.0). Chyba skriptu = bez výstupu (bez allow).
  Neověřeno: zda hook `allow` v režimu `auto` přeskočí i klasifikátor; ověřit na první session s 0.11.0.
- **Kořen `/` a `/*` je vždy riziko**; vzdálené `~` = `/home/~`; `cd` na neznámý cíl = neznámý adresář.
- **Mazání a přepis vyvolá okno jen v datovém úložišti a jen když nejde vrátit.**
  - Vratné: `/tmp`, `/var/tmp`, `/dev/shm`, `/run/user/<uid>` (mimo `gvfs` a `doc`), scratchpad, `~/.cache`,
    `~/.claude/jobs/*/tmp`, paměť Claude, adresář projektu (`CLAUDE_PROJECT_DIR` i `cwd`; domov a `/` ne), `__pycache__`
    a `*.pyc` kdekoli; lokálně i soubor sledovaný v gitu a čistý (`git status --porcelain --ignored` prázdné, timeout 3 s).
  - Datová úložiště lokálně: domov, `/home`, `/root`, `/mnt`, `/media`, `/run/media`, `/srv`, gvfs.
  - Vzdáleně (`ssh host '…'`, `pct exec N -- …`, sleduje se `cd`): `/mnt`, `/media`, `/home`, `/srv/dev-disk-*`, `/export`,
    `/var/lib/vz`, `/var/lib/pve`, `/etc/pve`, `/config` (HA); vratné je tam navíc `*.log`, `*.log.N` a každá cesta se
    segmentem obsahujícím `claude` (`/root/claude`, `/config/zalohy-claude`). Jinde (např. `/srv/cfd`, `/opt`) bez okna.
  - Proměnné: dosadí se přiřazení v příkazu a `${X:-výchozí}` (známá hodnota, jinak výchozí); neznámá proměnná rozhodne
    podle pevného začátku cesty, bez něj okno. Od 0.15.1 i proměnná smyčky `for X in SLOVA` (= společný adresář slov
    + `*`, např. `data/*.csv`); se `$(…)` ve slovech zůstane neznámá. Důvod: Winglety 20. 11. 2026, okno „mv do cesty
    s neznámou proměnnou ($f)“ u `for f in data/*_zatizeni.csv; do … mv data/$b.novy $f; done` v projektu.
- Nově hlídá i nástroj `Read` na tajné soubory; `~/.ssh/known_hosts*` je veřejný, zápis do něj se neptá.

`ask` vrací jen pro:
- **(a) nevratnou ztrátu dat:** `rm`, `rmdir`, `unlink`, `shred`, `truncate`, `find -delete`/`-exec rm`, `xargs rm`,
  `rsync --delete` a přepis (`>`, `tee` bez `-a`, cíl `mv`/`cp`/`install`, `sed -i`/`perl -i`) v datovém úložišti, které
  nejde vrátit (viz výše). Destruktivní git (`reset --hard`,
  `clean -f`, `branch -D`, `push --force`, `checkout --`, `restore`, `stash drop|clear`; mimo scratchpad a `/tmp`) a operace
  ničící disky (`mkfs`, `wipefs`, `parted`, `fdisk`, `dd of=/dev/…`, `cryptsetup luksFormat|erase`, `lvremove`…);
- **(b) čtení obsahu tajných souborů** (`.bash_history`, soukromé klíče v `~/.ssh`, `.gnupg`, `.netrc`, `.env` a vzory
  z `~/.config/marek-hooks/tajne.txt`). Od 0.16.1 se u obou klientů kontroluje i vstupní přesměrování (`<`, `0<`)
  a skutečný cíl symbolického odkazu. Neptá se u příkazů, které soubor jen použijí nebo vypíšou jméno (`ssh -i`, `ls`,
  `stat`, `chmod`, `git`…), ani u veřejných částí `~/.ssh` (`config`, `known_hosts`, `*.pub`, `authorized_keys`);
- **(c) změnu nastavení a hooků Claude Code a klíčů:** zápis, úprava i mazání v `~/.claude/settings*.json`, `~/.claude/hooks`,
  `~/.claude/plugins`, `~/.config/marek-hooks`, `/etc/claude-code`, `~/.ssh`, `~/.gnupg` (i přes Edit/Write).

**Bez dotazu:** `sudo` a systémové změny (`dnf`, `systemctl`, zápis do `/etc`, `chmod`, `mount`), `git push`, běhy modelů
a agentů (o modelu agenta od 0.18.0 rozhoduje dohoda o agentech, ne okno), Edit/Write mimo nastavení Claude (Claude Code je umí vrátit přes checkpoint), `AskUserQuestion`.
Příkazy uvnitř `ssh host '…'` a `pct exec N -- …` se hodnotí podle vzdálených datových úložišť (viz 0.11.0);
tajemství se tam nehodnotí.

Zahazování `AskUserQuestion` podle textu otázky a blok otázky na konci tahu (oboje 0.7.0) jsou zrušené: heuristika by
zamítla 22 z 35 skutečných otázek, i schválení kopírování dat, které si Marek vyhradil. Kdy se ptát, určuje `pravidla.txt`.

Brána báze (od 0.20.0 jen u Codexu, viz [Od 0.20.0](#od-0200-méně-předepsaného-postupu-podle-anthropicu-rozhodnutí-marka-11-12-2026)):
dokud session nezavolala `pravidla`, hook zamítne nástroje kromě nástrojů báze a výjimek v `CODEX_BRAIN_FREE`
(`tool_search`, `request_user_input`, nástroje zdrojů MCP); po 2 zamítnutích propustí (konektor nemusí být dostupný).
Subagenty nehlídá. Stav je v `$XDG_RUNTIME_DIR/marek-hooks-codex-<uid>/<session_id>.baze`.

Tajné cesty specifické pro stroj (např. soubory s tokeny) **nejsou v repu** (repo je veřejné). Jsou v lokálním souboru
`~/.config/marek-hooks/tajne.txt`: jeden regulární výraz na řádek, `#` komentář. Chybí-li soubor, platí jen obecné vzory.

`stop-guard.py` (Stop): upozornění „hotovo bez ověření“ a „commit bez dokumentace“ jdou jako `additionalContext`;
druhé volání v téže odpovědi (`stop_hook_active`) mlčí. Potřebuje přepis session (`--no-session-persistence` ho nevytvoří).

**Nová verze platí až v nové session.** Běžící session drží verzi pluginu, se kterou startovala
(`…/synced/<bucket>/marek-cc-hooks~gN/.in_use/<PID>`); ověřeno 29. 10. 2026: dvě session z 26. 10. a 29. 10. 13:38 běžely
s 0.6.0, ačkoli 0.7.0 už byla stažená.

### Od 0.10.0: nejdřív výsledek, pak zápis do báze (rozhodnutí Marka, 14. 11. 2026)

Do 0.9.0 plugin nařizoval zapisovat do báze „hned“ (`baze-start.sh`) a `stop-guard.py` to po každé změně
připomínal. Měření z přepisů session na notebooku fedora za 30 dní do 14. 11. 2026 (25 session): 594 volání
`zapis`, z toho 544 ve stejném tahu jako práce (dřív, než Marek výsledek viděl), 490 opakovaných přepisů téže
poznámky v jedné session, průměrně 13 594 znaků na zápis (posílá se celá poznámka). Při nesouhlasu s výsledkem
se tak zapisovalo a opravovalo zbytečně.

Od 0.10.0 platí pořadí: výsledek Markovi, po jeho reakci (souhlas, nebo pokračování bez námitky) zápis do báze,
jednu poznámku jednou za téma. Dokumentace projektu (README, HANDOFF, docs/) zůstává ve stejném commitu se změnou.

| Místo | Změna |
|---|---|
| `pravidla.txt` | nová sekce „Nejdřív výsledek, pak zápis do báze“ (znění platí i pro profil claude.ai) |
| `baze-start.sh` | místo „zapisuj hned“: výsledek nejdřív Markovi, zápis po jeho reakci |
| `baze-precompact.sh` | zapsat jen to, co Marek už viděl; ostatní do shrnutí jako čekající na zápis |
| `stop-guard.py` | upozornění (b) už nepřipomíná bázi a spouští se jen při `git commit` bez dotčené dokumentace projektu (dokument upravený přes Edit/Write nebo zmíněný v příkazu) |
| `pretool-guard.py` | brzda zápisu, viz níže |

Brzda zápisu: `zapis` v tahu, kde už běžel jiný nástroj než báze (`ToolSearch`, `AskUserQuestion` a
`ReadNotifications` se nepočítají), hook poprvé zamítne s odkazem na pravidlo. Projde, když Marek v poslední
zprávě o zápis výslovně požádal (slova zapiš, zapsat, do báze, výtah), a při opakovaném volání v témže tahu
(session bez Marka: naplánovaná úloha, práce pro řídící session). Subagenty nehlídá; nejde-li přepis session
přečíst, zápis projde. Stav je v `$XDG_RUNTIME_DIR/marek-hooks/<session_id>.zapis`.
Cena brzdy: zamítnuté volání už nese celý text poznámky, který model vygeneroval zbytečně.
Vypnutí bez nové verze: proměnná prostředí `MAREK_ZAPIS_BRZDA=off`. Návrat celé změny: `git revert` commitu 0.10.0.

Mimo plugin musí stejné pořadí říkat profil claude.ai (chat a Cowork hooky nemají) a pravidla báze (§10, mění
správce na serveru).

### Od 0.14.0: stejná pravidla pro Codex a ChatGPT; od 0.15.0 rovnocenná alternativa a křížová kontrola (rozhodnutí Marka, 20. 11. 2026)

**Proč.** Hlavní asistent je Claude; ChatGPT chat a Codex chce Marek používat se stejnými pravidly práce, a to (od 0.15.0)
nejen na jednoduché úkoly, ale jako rovnocennou alternativu se silnými modely (šetří drahé tokeny Claude) a pro
křížovou kontrolu kódu a závěrů Claude. Ruční `~/.codex/AGENTS.md` z 10. 10. 2026 se s pravidly Claude rozešel (ptal se před každou změnou,
zakazoval push i běhy modelů). **Marek zvolil:** úkoly do Codexu a ChatGPT posílá on i Claude; Codex a ChatGPT mají
bázi Second Brain se čtením i zápisem; pravidla Codexu se synchronizují automaticky z pluginu. **Od 0.15.0:** je-li Marek
u práce, přesun do Codexu, model a effort vybírá on (výběrové okno); bez Marka rozhoduje Claude sám. Křížová kontrola
Codexem u významných změn a závěrů. Model se neváže na verzi: nejvyšší verze rodiny z `~/.codex/models_cache.json`
(Astra na analýzu, těžkou práci a kontrolu, Sol na běžnou); effort `medium` na běžnou práci a kódování, `high` na analýzu, diagnostiku, návrh, kontrolu a kód s dopadem. Zákaz Astry
platí dál jen v dílně.

- **`codex/AGENTS.md`:** pravidla pro Codex. Odvozená z `hooks/pravidla.txt` bez částí vázaných na Claude Code (hooky,
  AskUserQuestion, subagenti, CronCreate, dílna) a s rolí Codexu (rovnocenná alternativa pro jednoduchou i těžkou práci; zadání od
  Claude se smlouvou končí `STAV: hotovo/chyba`; při křížové kontrole nezávislé nálezy s doklady) a sekcí Second Brain (`kdo` = `codex-<stroj>`). **Mění se ve stejném
  commitu s `pravidla.txt`.**
- **Rozvoz do Codexu:** 0.14.0–0.16.1 zapisoval plugin pro Claude (`hooks/codex-start.py`) do `~/.codex`. Od 0.17.0 je
  repo zároveň nativní plugin Codexu, viz sekce [Codex](#codex-od-0170-nativní-plugin).
- **`chatgpt/vlastni-pokyny.md`:** text vlastních pokynů ChatGPT (Nastavení → Personalizace → Vlastní pokyny →
  ChatGPT: velké pole pokynů 1 145 znaků, Přezdívka, Více o vás 190 znaků; rozložení podle snímku 20. 11. 2026, limit délky
  neověřen). ChatGPT nemá hooky, text vkládá Marek ručně po každé změně.
- **`pravidla.txt`, sekce „Claude, Codex a ChatGPT“:** Claude Code posílá do Codexu samostatně vymezenou práci,
  hlavně hromadnou a dlouhou; s Markem u práce po jeho volbě, bez něj sám (`codex exec … -m <model> -c model_reasoning_effort=<effort> --dangerously-bypass-approvals-and-sandbox -o <soubor>
  "<zadání>" < /dev/null`, na pozadí, hlídaný jako každá delegace) a výsledek sám zkontroluje; před pushem nebo nasazením
  významné změny a u závěrů s dopadem spustí křížovou kontrolu Codexem (Astra) bez svého zdůvodnění, nálezy ověří a
  u neshody předloží Markovi oba názory. Dostupné modely: `~/.codex/models_cache.json` (20. 11. 2026 obě `gpt-6.2-astra`
  i `gpt-6-astra` odpověděly přes `codex exec -m`).
- **Strážce také v Codexu (od 0.15.2):** původně jen pro Bash. Aktuální instalace a pokrytí jsou v sekci [Codex](#codex-od-0170-nativní-plugin).
- **Báze v Codexu (na každém stroji jednou ručně):** `codex mcp add second-brain --url https://edge.lumatech.cz/mcp`
  (otevře přihlášení OAuth do báze v prohlížeči) a v `~/.codex/config.toml` pod `[mcp_servers.second-brain]` řádek
  `default_tools_approval_mode = "approve"`, jinak `codex exec` volání báze odmítne („vyžaduje schválení, které politika
  ‚never‘ neumožňuje“). Ověřeno 20. 11. 2026 na fedoře (Codex 0.171.0): `codex exec` bez obcházení schválení zavolal
  `pravidla` a `hledej` a vrátil správnou cestu poznámky. **Past:** `codex exec` spuštěný bez `< /dev/null` zůstal viset na
  „Reading additional input from stdin...“.
- **Báze v ChatGPT:** připojuje Marek v ChatGPT (vlastní konektor na `https://edge.lumatech.cz/mcp`, OAuth); postup
  a výsledek v bázi (`hledej` ChatGPT konektor).
- Testy: `tests/test-codex-parita.py` (manifest a hooky pluginu Codexu, úklid staré instalace, pravidla při startu, strážce, brána a brzda, Stop, dohled, ACK).

### Od 0.13.0: navázání po zhuštění kontextu (rozhodnutí Marka, 20. 11. 2026)

**Proč.** Marek chce zadat práci na mnoho hodin a po automatickém zhuštění (autokompakt) pokračovat tam, kde skončila.
**Co platí bez pluginu (ověřeno 20. 11.):** Claude Code ukládá všechny zprávy do přepisu session na disk (JSONL v
`~/.claude/projects/…`); kompakt z něj nic nemaže a shrnutí na přepis odkazuje cestou. Shrnutí samo obsahuje „Current Work“,
„Next Step“ a pokyn pokračovat bez dotazů. Běžící subagenti a budíky (CronCreate) žijí v procesu session, kompakt je neruší
(neověřeno měřením, plyne z toho, že kompakt session nerestartuje).
**Co dělá plugin:**
- **(a) `baze-precompact.sh`:** dokumentace: „`PreCompact`: your stdout becomes instructions for the compaction summary“
  (https://code.claude.com/docs/en/hooks). Text proto říká, co musí shrnutí zachovat (zadání doslova, rozhodnutí, hotovo/zbývá/
  další krok, delegace a budíky s ID, stavový soubor, slepé uličky, co čeká na zápis do báze). Do 0.12.0 tu bylo „zapiš teď do
  báze“, což shrnující model udělat nemůže (nevolá nástroje).
- **(b) `pravidla.txt`, sekce „Dlouhá práce a zhuštění kontextu“:** práce nad hodinu vede `HANDOFF.md` v kořeni projektu a
  aktualizuje ho po každém kroku; přežije i pád session, nejen kompakt.
- **(c) `pravidla-start.sh`:** při `source` `compact` přidá připomínku: přečíst stavový soubor, ověřit delegace a budíky
  (CronList), pokračovat bez dotazů, detaily hledat v přepisu. Otevřené delegace vypíše `dohled-start.py` (0.12.0).
- PostCompact hook se nepoužívá: podle dokumentace nemá vliv na výsledek kompaktu a shrnutí je v přepisu tak jako tak.
**Testy:** `tests/test-dohled.py` (compact → připomínka; startup/resume/clear bez ní; prázdný vstup; text PreCompact bez pokynu
k zápisu a pod limitem 10 000 znaků).

### Od 0.12.0: dohled nad delegovanou prací (rozhodnutí Marka, 19. 11. 2026)

**Proč.** V noci 18./19. 11. (projekt Winglet) řídící session delegovala sérii výpočtů, všech 6 variant spadlo a server od 7:11
stál. Nikdo to nehlídal: jediná „kontrola“ byla smyčka čekající na soubor s jiným jménem, než jaké výsledek dostal. Stejná chyba
hrozí všude, kde šéf deleguje (subagenti, agenti jiných session, procesy na pozadí): podřízený potichu stojí a nikdo se to nedozví.
Cíl není 100 % spolehlivost, ale aby žádná delegovaná práce nestála nepozorovaně déle než 30 min (šéf ji opraví, nebo dostane
Marek notifikaci). Návrh: `NAVRH_dohled_agentu.md` (session Winglety), schválený rozsah A + B1–B4 (B3 zúžené podle Marka); B5 (signál
pro vnějšího hlídače) a C (ntfy, vnější hlídač) se nedělají.

**Co přibylo.**
- **A, `pravidla.txt`: sekce „Kdo deleguje, ten hlídá“.** *(Od 0.20.0 zúženo, viz [Od 0.20.0](#od-0200-méně-předepsaného-postupu-podle-anthropicu-rozhodnutí-marka-11-12-2026).)* Zadání má HOTOVO / ODHAD / SIGNÁL / PŘI CHYBĚ; každý subagent běží na pozadí;
  budík `CronCreate` (nejvýš po 15 min) se zakládá s první otevřenou delegací a ruší po poslední; při probuzení šéf kontroluje skutečný
  stav (u subagenta `stat` jeho výstupního souboru, beze změny déle než 15 min = stojí); nejde-li to vyřešit, píše Markovi přes
  `PushNotification` (nativní notifikace Claude na telefon přes Remote Control; ne ntfy).
- **B1 + B2, `stop-guard.py` + sdílený modul `hooks/dohled.py`: Stop blokuje, když je otevřená delegace a žádný budík.** *(Od 0.20.0 zúženo, viz [Od 0.20.0](#od-0200-méně-předepsaného-postupu-podle-anthropicu-rozhodnutí-marka-11-12-2026).)*
  Kniha delegací se **nevede v souboru ani novými hooky**; Stop ji při každém volání odvodí z přepisu session (`transcript_path`).
  Blok je vždy `decision: block`, i při `MAREK_STOP_MODE=advisory`; při `stop_hook_active` hook mlčí (žádná smyčka).
  - *Otevřená delegace:* (a) `Agent`, který se opravdu spustil na pozadí (`toolUseResult.status == "async_launched"`);
    parametr `run_in_background` se od 0.17.1 nevyžaduje, jen výslovné `false` znamená popředí a nesleduje se; (b) `Bash` s `run_in_background` true (`toolUseResult.backgroundTaskId`);
    (c) `SendMessage` jiné session (`recipient_kind` `session` nebo `name`, ne `main`, ne `agent`), jehož `message` obsahuje
    `HOTOVO:` a nezačíná `[ACK]`, `STAV:` ani `ODPOVĚĎ:`.
  - *Uzavření:* `<task-notification>` se stavem `completed`/`failed`/`killed`/`stopped` (user záznam i attachment `queued_command`),
    mezitímní oznámení („is waiting on its own background work“, „has not reported yet“) neuzavírá; sběrné oznámení po restartu
    („didn't finish before the previous session ended“, víc `<task-id>`, `status stopped`) uzavře všechna uvedená ID; `TaskStop` s ID
    (i když skončí chybou „not running“, úloha už neběží); u (c) příchozí zpráva od téže session (`origin.from` nebo `origin.name` =
    adresát) obsahující `STAV: hotovo` / `STAV: zrušeno`, nebo vlastní odchozí zpráva tomuto adresátovi začínající `STAV: zrušeno`.
  - *Aktivní budík:* `CronCreate` recurring (výchozí true) nesmazaný `CronDelete` a mladší než 7 dní (po 7 dnech ho Claude Code
    ruší sám), nebo one-shot nesmazaný s `nextFireAt` v budoucnosti. Interval se nekontroluje (pravidlo „nejvýš po 15 min“ je v textu
    pravidel, ne v hooku).
  - *Výkon:* přepis se čte po řádcích jako bajty a JSON se parsuje jen u řádků s klíčovými slovy; 377 MB přepis 0,5 s, 77 MB
    syntetický 0,05 s; rozpočet 1 s, po jeho překročení nebo při chybě fail-open (nic se neblokuje). Nedopsaný poslední řádek se přeskočí.
- **B3, `pretool-guard.py`: zadání musí mít smlouvu.** *(Od 0.20.0 zúženo, viz [Od 0.20.0](#od-0200-méně-předepsaného-postupu-podle-anthropicu-rozhodnutí-marka-11-12-2026).)* `Agent` (jakýkoli `subagent_type`, i volaný subagentem) musí mít
  prompt s `HOTOVO:` i `PŘI CHYBĚ:` a nesmí mít `run_in_background: false`, jinak `deny` („Subagent musí běžet na pozadí … Agent
  v popředí blokuje tah a během něj se nespustí žádný budík, takže by ho nikdo nehlídal“). Chybí-li `run_in_background`, hook ho
  od 0.17.1 doplní na `true` (`updatedInput`) a volání povolí; dřív ho zamítal, viz [0.17.1](#0171). Důvod (Marek): i krátký subagent může běžet hodiny;
  agent v popředí drží tah šéfa a `CronCreate` se spouští jen při nečinnosti. `SendMessage` delší než 300 znaků musí obsahovat oba
  štítky, jinak `deny` („Zadání bez smlouvy … začni zprávu STAV: nebo ODPOVĚĎ:“); výjimky: `[ACK]`, `STAV:`, `ODPOVĚĎ:` na začátku,
  `to` = `main`, nestringová zpráva. Zbytek `pretool-guard.py` (0.11.0) beze změny.
- **B4, `dohled-start.py` (SessionStart):** při `source` `resume` a `compact` projde přepis toutéž funkcí a vypíše „Otevřené delegace
  z minula: … – ověř jejich stav, než budeš pokračovat.“ Při `startup`/`clear` mlčí. Budík se tu nezohledňuje (po restartu je mrtvý).
- **Vypínač:** `MAREK_DOHLED=off` vypne vše (Stop, PreToolUse i SessionStart).

**Odkud jsou ověřené tvary** (skutečné přepisy `~/.claude/projects/*/*.jsonl` z 26. 10. až 19. 11. 2026, Claude Code 2.1.327; sessions
Winglet `1efe5b0c…`, `b406091a…`, `af1c44aa…`, `394fc24e…`, `24b4069d…`):
- `Agent` tool_use: `input.run_in_background` je v přepisu **řetězec `"true"`** i bool; výsledek: záznam `user` s `toolUseResult`
  `{isAsync, status: "async_launched", agentId, outputFile, …}` a textem „Async agent launched successfully … agentId: …“.
- `Bash` tool_use s `run_in_background: true`; výsledek: `toolUseResult.backgroundTaskId` a text „Command running in background with ID: …“.
  Příkaz, který přesáhl 120 s a Claude Code ho sám přesunul na pozadí („was moved to the background“), se **nesleduje** (v tool_use
  není `run_in_background`).
- `<task-notification>`: `<task-id>`, `<tool-use-id>`, `<output-file>`, `<status>`, `<summary>`, `<result>`; v přepisu jako `user` (obsah
  řetězec, `origin.kind: task-notification`), jako `attachment` (`queued_command`, `commandMode: task-notification`) a jako
  `queue-operation` (ten se ignoruje, je to jen fronta). Stavy v přepisech: completed, failed, killed, stopped.
- `CronCreate`: `input {cron, prompt, recurring}`; výsledek `toolUseResult {id, humanSchedule, recurring, durable, nextFireAt}`
  (`nextFireAt` v ms), text „Scheduled one-shot task …“ / „Scheduled recurring job … Auto-expires after 7 days“. `CronDelete`:
  `input.id`, výsledek „Cancelled job …“. `TaskStop`: `input.task_id`.
- `SendMessage`: `input {to, message, summary, type, recipient, recipient_kind (session|name|agent), content}`; `content` je zkrácená
  kopie, proto se čte `message`; výsledek `toolUseResult {success, msg_id}`. Příchozí zpráva od jiné session: záznam `user` (`isMeta`)
  nebo `attachment` s `origin {kind: "peer", from, name, fromMode, body}`; text obaluje `<cross-session-message from=… from-name=…>`.

**Neověřeno / omezení.**
- `ScheduleWakeup` se **nezohledňuje**: v žádném z přepisů na tomto stroji není jeho `tool_use` (jen ve výpisech nástrojů), tvar neznáme.
- Zda `CronCreate` budí session spolehlivě i během dlouhé nečinnosti a při uspaném notebooku (návrh počítal s vrstvou C, která se nedělá).
- Zda je při `resume` `transcript_path` souborem, který obsahuje i starý průběh. V přepisech se resume jeví jako pokračování téhož souboru
  (sběrné oznámení „didn't finish before the previous session ended“ je v něm hned za restartem), ale přímo ze SessionStart hooku
  to neověřeno; nenajde-li hook historii, mlčí.
- Recurring budík vytvořený před restartem session se v přepisu tváří jako aktivní, i když je po restartu mrtvý (session-only);
  Stop pak neblokuje (chyba je ve směru fail-open).
- Delegace podřízeným v jiné session se páruje jen podle adresy/jména odesílatele: odpoví-li peer z jiné adresy než `to` (např. zadání
  přes `uds:`, odpověď z `bridge:` bez shodného jména), delegace se neuzavře samočinně; uzavře se `STAV: zrušeno` odchozí zprávou.
  Zprávy subagentům (`recipient_kind: agent`) se nesledují.
- Zda hooky vidí zprávy od peerů během běžícího tahu (týká se jen `ack-guard.py`, dohled čte přepis).
- Tvary byly ověřeny na přepisech hlavní session; přepisy subagentů (`…/subagents/agent-*.jsonl`) se nepoužívají.

Testy: `python3 tests/test-dohled.py` (60 případů nad syntetickými přepisy ve výše uvedeném tvaru; Stop, SessionStart, výkon, skutečné přepisy),
doplněné případy v `tests/test-hooks.py` (Agent, SendMessage) a `tests/test-stop.py`.

### Od 0.18.0: dohoda o agentech (rozhodnutí Marka, 6. 12. 2026)

**Co se stalo.** 6. 12. 2026 session pustila osm subagentů nástrojem `Agent` bez parametru `model`. Zdědili model session
(Fable) a za čtvrt hodiny vyčerpali pětihodinový limit a asi čtvrtinu týdenního. Okno oprávnění to neřeší: práce na pozadí
(v noci) by na něm stála. **Marek rozhodl:** o modelu agenta rozhoduje dohoda, kterou potvrdil předem; hook kvůli modelu
nikdy neotevírá okno. Platí pro každé spuštění agenta, bez vypínače (ani `MAREK_DOHLED=off`, ani `MAREK_HOOK_ALLOW=off`).

**Jak se hook chová** (`pretool-guard.py`, jedna funkce `dohoda_agentu` pro všechny cesty):
- Když agent nemá model výslovně, hook ho zamítne (`deny`): „Uveď model výslovně; bez něj agent dědí model session nebo
  výchozí model. Model a počet agentů určuje dohoda s Markem.“
- Když je model volný (výchozí rodiny `haiku`, `sonnet`, `luna`, `sol`, `terra`), projde jako dřív. Rodina je podřetězec
  názvu bez ohledu na velikost písmen: `sonnet` sedí na `claude-sonnet-4-6`, `luna` na `gpt-6-luna`.
- Když je model drahý (vše ostatní: `fable`, `opus`, `astra` i neznámý model) a platná dohoda pro tento projekt ho má
  (a není vyčerpaný její počet), agent se spustí. Hook přičte spuštění a Markovi ukáže řádek (`systemMessage`):
  „Spuštěn agent na modelu opus podle dohody winglet (Přepočet variant), 2. z 6.“
- Když je drahý model mimo dohodu (žádná dohoda, jiný projekt, prošlá, vyčerpaná, jiné modely), hook ho zamítne:
  „Model X není v dohodě o agentech pro tento projekt (<důvod>). Použij volný model (…), nebo navrhni Markovi dohodu;
  soubor dohody mění jen Marek.“ Nikdy `ask`.
- Když je soubor dohody nečitelný nebo neplatný (JSON, typy klíčů, datum), drahé modely se zamítnou s důvodem, volné
  projdou (výchozí seznam).
- Kde hook model čte: `Agent` (i starší název `Task`) parametr `model`; `subagent_type` `fork` běží vždy na modelu
  session, posuzuje se jako model `fork` (dohoda ho musí mít v `modely`). `Workflow` projde jen s dohodou s
  `workflow: true` (jedno spuštění). Dílna (`…D_lna__zadej_ukol` i `mcp__dilna__zadej_ukol`) parametr `vedouci`, chybí =
  `sonnet` (výchozí hodnota nástroje). Bash (i přes `sudo`, `timeout` včetně `1.5`/`2.5m`, `nohup`, `env`, `setsid`,
  `stdbuf`, `flock`, `bash -c`/`-lc`/`-c -l`, `ssh host …` s uvozovkami i bez, `$(…)` a `` `…` `` i v uvozovkách):
  `claude -p`/`--print` s `--model X`/`--model=X`, navíc `--fallback-model X` jako další model; `codex exec`/`codex e`/
  `codex review` s `-m X`/`-mX`/`--model X`/`--model=X`/`-c model=X`/`-cmodel=X`/`--config=model=X`. S `-h`, `--help`,
  `-V`, `--version` to spuštění není. Totéž v Codexu (stejný rozbor Bash).
- Když posouzení selže, zavírá: nečitelný soubor dohody (i hluboce vnořený JSON) = drahé `deny`; chyba rozboru příkazu
  Bash, ve kterém je slovo `claude` nebo `codex` = `deny` („Příkaz se nepodařilo rozebrat, spusť ho jednodušeji“), jinak
  jako dřív; nečekaná chyba u `Agent`/`Task`/`Workflow`/dílny = `deny`.
- Smlouva a pozadí (B3 u 0.12.0) mají přednost; zamítnuté volání nic nepřičte a doplněné `run_in_background: true`
  (`updatedInput`) funguje dál.
- Počítadlo: `~/.local/state/marek-hooks/agenti-pocty.json` (`{"id dohody": počet}`), zápis pod zámkem (`fcntl.flock`,
  souběžná volání `Agent` v jedné zprávě; test: 8 souběžných volání proti `nejvys: 3` → projdou právě 3). Počítá se podle
  `id`: nový počet = nové `id` (nebo vyšší `nejvys`). Složka počítadla je v chráněných cestách jako soubor dohody:
  přepsání nebo smazání počítadla nástrojem otevře okno (hook sám zapisuje přímo). Nečitelné počítadlo nebo jiná chyba
  při počítání = drahý model se zamítne.

**Soubor dohody** `~/.config/marek-hooks/agenti.json` (na každém stroji; chybí-li, platí jen volné modely). Složka je
v chráněných cestách, takže zápis do souboru (Write, Edit, `>`, `tee`, `cp`) otevře okno: dohodu mění jen Marek.
Session navrhne, kteří agenti, na jakých modelech a kolik; po Markově „ano“ ji zapíše a Marek zápis potvrdí v okně.
Vzor (JSON nemá komentáře; vysvětlivky jsou pod ním):

```json
{
  "volne": ["haiku", "sonnet", "luna", "sol", "terra"],
  "dohody": [
    {"id": "winglet", "projekt": "~/ai-agents/claude/Winglet", "ucel": "Přepočet variant", "modely": ["opus"], "nejvys": 6,
     "plati_do": "2026-12-10"},
    {"id": "uklid-baze", "projekt": "~/ai-agents/claude", "ucel": "Úklid poznámek báze", "modely": [], "workflow": true, "nejvys": 1},
    {"id": "kontrola-astra", "ucel": "Křížová kontrola Codexem", "modely": ["astra"]}
  ]
}
```

- `volne`: rodiny bez dohody; klíč vynechat = výchozí seznam.
- `id` krátké jméno; `projekt` adresář (platí pro práci v něm a pod ním; vynechat = všude); `ucel` text pro Marka;
  `modely` rodiny; volitelně `nejvys` (nejvyšší počet spuštění), `plati_do` (datum ISO, včetně), `workflow: true`.
- Přidat dohodu = přidat záznam; zrušit = smazat záznam (nebo `plati_do` do minulosti). Počítadlo se nemaže.

**Co hook nepokrývá** (ověřeno křížovou kontrolou 6. 12. 2026, vědomě neřešeno):
- Spuštění agenta: interaktivní `claude` bez `-p` a `codex` bez `exec`/`review`; spuštění přes `tmux`, `screen`,
  `systemd-run`, `script -c`, `su -c`, `eval`, `npx`, `watch`; `claude --agents '{…"model"…}'`; navázání práce přes
  `SendMessage` (běžící agent zůstává na svém modelu); `spawn_agent` v Codexu (zda vstup nese pole s modelem, není
  ověřeno; kontrola se nemění); modely uvnitř skriptu Workflow (dohoda povolí Workflow jako celek); běhy ve smyčce nebo
  ve skriptu (`for …; do claude -p …`, `python3 -c`) se počítají jednou podle textu příkazu, resp. vůbec; `codex -p <profil>`
  s modelem v profilu se bere jako model neuvedený.
- Dohoda: rodina je podřetězec názvu, takže model `sol-opus` projde jako volný; dohoda se váže na `cwd` session, ne na
  `cd` nebo `-C` v příkazu; spuštění se přičte i tehdy, když týž příkaz vyvolá okno (např. s mazáním dat) a Marek ho
  odmítne; volné modely se nepočítají.
- Ochrana chráněných cest (starší obecná mezera, týká se i `settings.json`): zápis přes `dd of=`, `curl -o`, `wget -O`,
  `rsync`, `scp`, `tar -C`, `unzip -d`, `awk -i inplace`, `sponge`, `ed`/`ex`/`vim -es`, `git -C … checkout`, nástroj
  `MultiEdit` a souborové nástroje MCP.

### Od 0.30.0: paměť Claude jen se souhlasem a s malým objemem (Marek 1. 1. 2027)

**Proč:** paměť (`~/.claude/projects/<projekt>/memory/`) se načítá do nového rozhovoru a Claude Code do ní sám píše. Měla 141 souborů:
opis báze, stav projektů a říjnové pokyny, které už neplatily a nový rozhovor je bral jako platné. Marek: „v paměti by nemělo nic
být, co je v second brainu“, patří tam „osobní věci“, ne projektové.

- **Pravidlo** v `pravidla.txt`: agent do paměti sám nepíše, znění navrhne a zapíše ho až po „ano“.
- **Hlídač:** Edit a Write do paměti otevře okno se zněním; bez Marka u práce se zamítne. Zápis příkazem (`>`, `>>`, `tee`, `cp`, `mv`,
  `sed -i`) se zamítne vždy, v okně by znění nebylo vidět. Mazání se neptá.
- **Objem na jednu složku paměti:** 10 poznámek, 300 znaků textu (700 i s hlavičkou), seznam `MEMORY.md` 1 000 znaků. Nad strop se
  zápis zamítne, kromě zkrácení staré dlouhé poznámky. Čísla jsou v `pretool-guard.py` (`PAMET_…`).
- Nevidí zápis ze skriptu (`python3 -c …`) ani paměť přesunutou jinam přes `autoMemoryDirectory` mimo `~/.claude/projects/*/memory`.
  Znak `>` v uvozovkách rozbor příkazu plete s přesměrováním (starší mez, týká se všech hlídaných míst): `grep '>' <paměť>` zamítne,
  `echo ">" > <soubor>` naopak neposoudí.
- Zápis příkazem zamítne i v Codexu, tam do paměti Claude nemá co psát.
- Kvůli stropu pravidel 9 000 znaků je kratší věta o zápisu do báze (podrobnosti má nástroj `pravidla`) a o výtkách a chybí
  věta o navázání po zhuštění, tu dává `pravidla-start.sh` sám.

### Od 0.29.1: kontrola dokumentace při pushi z kořene repa (31. 12. 2026)

- Když měl kořen repa vlastní `HANDOFF.md` a pushovalo se z něj, posoudil se jen kořen a projekty pod ním ne.

### Od 0.29.0: kontrola dokumentace, agenti jen s povolením a díra v rozboru příkazů (Marek 31. 12. 2026)

- **Oprava hlídače:** příkaz po `)` `;` nebo po `&&` a novém řádku se do 0.28.2 neposoudil (`ls &&⏎rm -rf ~/Dokumenty` prošlo).
  Na 700 skutečných příkazech s tímhle tvarem se rozhodnutí změnilo u jednoho.
- **Kontrola dokumentace při `git push`** je háček gitu pre-push, `hooks/dokumentace.py`, testy `tests/test-dokumentace.py`. Zapojuje se
  do každého repa zvlášť: `python3 ~/cc-hooks-plugin/hooks/dokumentace.py --zapoj <repo>`; odpojení = smazat `.git/hooks/pre-push`.
  Týká se jen Claude Code, ne Marka v terminálu, Hermesu, časovačů ani Codexu.
  - Stupeň 1: push zastaví, když odchází kód projektu bez jediného dokumentu `.md`, když odcházející `HANDOFF.md` má přes 60 řádků
    nebo odkazuje na soubor, který neexistuje. Projekt = nejbližší složka s `HANDOFF.md`.
  - Stupeň 2, od 300 řádků: dokumentaci má předtím porovnat jiný agent (název „Kontrola dokumentace“). Zatím se jen zapisuje do
    `~/.local/state/marek-hooks/dokumentace.jsonl`.
  - Po dvou zastaveních push projde a agent má Markovi napsat, co zůstalo. Chyba kontroly push nezastaví.
  - Meze: `~/.config/marek-hooks/dokumentace.json`, výchozí `{"radku": 300, "handoff_radku": 60, "zastaveni": 2, "stupen2": "zapis"}`;
    `"stupen2": "stop"` začne zastavovat i velké změny. Vypnutí: `MAREK_DOKUMENTACE=off`. `git push --no-verify` hlídač odmítne.
- **Žádný agent na Claudu, GPT ani Gemini bez Markova povolení** (dřív byly volné Haiku, Sonnet, Luna a další): hlídač pustí jen to, co je
  v dohodě `~/.config/marek-hooks/agenti.json`. Nově posuzuje i `claude --bg`. Chytrolin 2 (OpenCode) je první volba, bez ptaní.
  Nevidí volání API ze skriptu, subagenty Codexu a Antigravity ani pokračování už spuštěného agenta; tam platí jen pravidlo.
- **Dohoda změněná mimo potvrzovací okno** (skriptem, v editoru): při spuštění agenta se otevře okno. Potvrzené znění drží otisk
  `~/.local/state/marek-hooks/agenti-potvrzeno.sha256`, zapisuje ho hook PostToolUse po úpravě nástrojem Edit nebo Write.
- Skill `delegace`: pořadí (Chytrolin 2, pak externí po povolení), co dělat, když nejde, a jak zapsat souhlas.

### Od 0.28.2: rešerše a kontrolu vlastní práce dělá jiný agent (Marek 31. 12. 2026)

- `pravidla.txt`, oddíl „Agenti“: rešerši, čtení mnoha souborů a kontrolu vlastní práce dělá agent s čistým kontextem. Kdo to smí
  být, upřesnila 0.29.0.

### Od 0.28.1: opravy po kontrole Codexem Astra a začátek práce (31. 12. 2026)

- `pravidla-start.sh`: hlavička souboru pravidel začíná „Pravidla pluginu marek-cc-hooks“. Pluginy do 0.28.0 ji neznají,
  berou soubor za cizí a nepřepíšou ho. Bez čitelné verze v `plugin.json` se novější pravidla nepřepisují, souběžné
  starty řadí zámek a starší plugin se ohlásí i v Codexu.
  Když zámek nejde založit nebo získat do 2 s, pravidla se zapíšou bez něj.
- `ack-guard.py`: zpráva ze session na stejném stroji nezastíní zprávu z jiného stroje ani z ntfy ve stejném textu.
- `pravidla.txt`: nová sekce „Začátek práce“ (číst jen to, co potřebuje další krok; kdy novou session; výjimka projektu
  má přednost), historie jen do `KRONIKA.md`, vrácené pokyny o úpravě dat a ověření pojistek.
- Skill `delegace`: soukromá data smí jen lokální model; OpenCode zase čeká na Markovo „ano“ (výjimka pro kontrolu kódu
  z 0.28.0 nebyla schválená).

### Od 0.28.0: kratší pravidla a méně planých zásahů (podle průzkumu z 31. 12. 2026)

Podklady, měření a zdroje: `~/ai-agents/claude/pravidla-agentu/` (NAVRH.md, CHYBY.md, ZDROJE.md, PRESUN.md).

- `hooks/pravidla.txt`: jen to, co platí v každé session. Postup u AI modelu je ve skillu `ai-model`, dlouhý běh a běh
  bez Marka ve skillu `dlouhy-beh`, komu co zadat, nezávislá kontrola a Workflow ve skillu `delegace`. Délku a to, že
  v pravidlech nejsou dějiny, hlídá `tests/test-pravidla.py`; důvody a data patří sem.
- `stop-guard.py`: kontrola slov „hotovo/ověřeno“ zrušená. Upozornění na commit bez dokumentace zůstává.
- `ack-guard.py`: zpráva ze session na stejném stroji se nepotvrzuje, doručení hlásí Claude Code. Remote Control a ntfy ano.
- `pravidla-start.sh`: soubor pravidel má v hlavičce verzi, starší plugin nepřepíše novější, a je-li v `~/cc-hooks-plugin`
  novější verze, session to řekne. Návrat ke staršímu obsahu proto jen přes `git revert` s vyšším číslem verze.
- `claude-ai/profil.py`: filtry podle nového znění (od 0.27.11 končil chybou).
- **Doručení na stroji s tímto repem:** plugin se čte přímo ze složky, nová verze platí od dalšího startu session nebo
  po `/reload-plugins`, bez obnovy marketplace v claude.ai. Připojení: `claude plugin marketplace add ~/cc-hooks-plugin`
  a `claude plugin install marek-cc-hooks@marek-hooks`. Kopie z účtu (`@synced`) se pak nenačte, místní má přednost.
  Pozor: rozdělaná změna ve složce platí hned pro nové session, proto se zkouší v klonu.
  Zpět: `claude plugin uninstall marek-cc-hooks@marek-hooks` a `claude plugin marketplace remove marek-hooks`.
- Ostatní stroje dál berou plugin z účtu: po vydání obnovit marketplace v claude.ai (Customize → Plugins).

### Od 0.27.11: kód kontroluje vždy jiný agent (Marek 30. a 31. 12. 2026)

**Proč:** na projektu Agentní brána byly zkoušky autora celou dobu zelené, a přesto nezávislí agenti s čistým kontextem
v sedmi kolech našli desítky skutečných chyb, několik vážných; část z nich vznikla v opravách z předchozích kol.
Marek pravidlo 31. 12. 2026 rozšířil na všechny projekty.

- `pravidla.txt`, „Hotovo až po ověření“: kontrola a zkouška jiným agentem před nasazením, opakovat do kola bez kritické
  chyby, nejdřív Chytrolin 2 (zdarma). Nahrazuje větu, že recenzenti z rodiny Claude jen na Markův pokyn.
- `codex/AGENTS.md`: táž zásada z pohledu toho, kdo kód píše, i toho, kdo ho kontroluje.
- Jen text pravidel, strážce ani jiné hooky se nemění. Postup a zadání, které se osvědčily:
  `~/ai-agents/claude/agentni-brana/kontroly/README.md`.

### Od 0.27.10: s rozmyslem, ne ukvapeně (Marek 29. 12. 2026)

**Proč:** jiná session během dne čtyřikrát restartovala běžící kontejner Hermes z neověřené domněnky (jednou po pádu
Markova rozdělaného běhu a bez ohlášení), pouštěla zkoušky tam, kde je Marek nevidí, nasadila 4 souběžné pomocníky
při stropu 4 dotazů (429), Markovu volbu ohodnotila jako chybu agenta a přidávala změny, než znala výsledek předchozích.

- `pravidla.txt` a `codex/AGENTS.md`: nová sekce „S rozmyslem, ne ukvapeně“; restart, který přeruší Markovu práci, jen
  s „ano“ k tomu přerušení (bod 1 seznamu „ano“); ověřit Markovu volbu před hodnocením „chyba“; vytknutou chybu hned
  zapsat a před dalším krokem téhož druhu přečíst. `chatgpt/vlastni-pokyny.md`: jen „(i restart)“, velké pole 1 487 znaků.
- **Strážce se nemění** (návrh, nenasazeno). `systemctl`, `docker` a `podman` se od 0.11.0 záměrně neptají a hook
  z textu příkazu nepozná, zda službu Marek zrovna používá, ani že už dal „ano“ v chatu; plošné okno by zastavovalo
  schválená nasazení a vlastní zkušební kontejnery, bez obsluhy by je zamítlo. Kdyby pravidlo nestačilo: seznam
  chráněných služeb v `~/.config/marek-hooks/sluzby.txt` (jedno jméno na řádek, mění Marek; bez souboru beze změny).
  V `check()` v `pretool-guard.py` by `docker|podman restart|stop|kill|rm` a `systemctl restart|stop|kill` se jménem
  ze seznamu (i přes `ssh` a `sudo`) daly okno, bez obsluhy `deny`; testy v `tests/test-hooks.py`. Nezachytilo by
  `compose`, `kill PID`, restart přes HTTP API nebo web ani příkazy uvnitř skriptu; okno by se ukázalo i po „ano“.

### Od 0.27.1: příkaz se smyčkou `for … in` git neposuzuje (Marek 14. 12. 2026)

`for f in a.txt b.txt; do rm $f; done` v projektu v gitu prošel bez okna, i když `a.txt` a `b.txt` v gitu nebyly:
proměnná smyčky přes víc slov se bere jako přibližný vzor „společný adresář/*“ a git posoudil všechny soubory
adresáře. Od 0.27.1 platí: **obsahuje-li příkaz smyčku `for NAME in`, git v něm o ničem nerozhoduje** (`reversible`),
mazání a přepis v projektu se posoudí jen podle místa (`/tmp`, scratchpad, cache, `__pycache__`), jinak okno. Když
rozbor příkazu spadne (např. hluboké vnoření), riziko zjištěné do té doby vyvolá okno, místo aby se ztratilo.
Obojí pojistku jen zpřísňuje: proti 0.27.0 může přibýt okno, nikdy ubýt. Cena: smyčka, která maže nebo přepisuje
i jen čisté soubory v gitu, se zeptá.

Proč tak hrubě: čtyři přesnější verze, které sledovaly hodnoty proměnných smyčky, neprošly křížovou kontrolou
(Antigravity Gemini 4 Neon 9 nálezů, Gemini 4 Carbon 8, Codex GPT-6.3 Astra třikrát 12, 9 a 13 nálezů, každá
verze přidala nové cesty, jak obejít okno). Doložené případy jsou testy „(0.27.1)“ v `tests/test-hooks.py`.

**Známé díry (stejné jako v 0.27.0, nesouvisí s gitem; příklad = pojistka pustí bez okna):**
- přepis přes `>`/`tee`/`cp` do proměnné smyčky, když přibližný vzor jako soubor neexistuje:
  `for f in c1.txt novy.txt; do echo x > $f; done`, `for f in *.txt; do echo x > "$f"; done`,
  `for f in novy ok; do cp a "$f"; done` (i chráněný soubor přes `{a,b}`);
- vzor se začátkem ve vratném místě: `for f in __pycache__/a __pycache__/../data.txt; do rm $f; done`;
- jediné slovo s mezerou jako zdroj i cíl: `for p in "a novy"; do cp $p; done`;
- `cp --target-directory=dir`, číselné jméno souboru u `>` (`echo x > "$f"` s hodnotou `1`).

### Od 0.27.0: kratší pravidla, skill `delegace` a výtah pro claude.ai (Marek 13. 12. 2026)

Marek: „A není to pro Clauda horší, že má tak obrovské pokyny … nezhoršuje se kvalita práce?“ Dokumentace Claude Code
(https://code.claude.com/docs/en/memory, „Write effective instructions“): „target under 200 lines per CLAUDE.md file.
Longer files consume more context and reduce adherence.“ Přesun návodů do skillu Marek nechal na Claudovi, kratší
profil schválil („to je jasné“).

- `skills/delegace/SKILL.md` (jen Claude, načte se s pluginem, do claude.ai se nenahrává): celé příkazy pro Codex,
  OpenCode a Antigravity, pojmenované relace, výběr modelu ze seznamu, postup křížové kontroly, úklid. Claude si ho
  načte, než práci předá (ověřeno čerstvou session Sonnet s `--plugin-dir`: příkaz vzala ze skillu).
- `pravidla.txt`, sekce „Claude, Codex a ChatGPT“: zůstaly zásady (komu co, kdo rozhoduje, model a effort, kontrola
  výsledku, kdy křížová kontrola), návody jsou ve skillu. 20 553 → 17 948 znaků. `codex/AGENTS.md` beze změny
  (návody na delegaci v něm nebyly).
- Profil claude.ai už není celý `pravidla.txt`: `python3 claude-ai/profil.py | wl-copy` vypíše výtah bez sekcí
  a odrážek, které platí jen pro práci na strojích (delegace, Workflow, HANDOFF, git, dočasné soubory, ssh klíče),
  a vět o shellu a hoocích, se dvěma bloky na konci (Kód kompletní, Second Brain); 9 037 znaků místo 20 909. Každý
  filtr musí sednout právě jednou, jinak skript skončí chybou.
- Křížová kontrola Codexem (`gpt-6.3-astra`, high) našla 13 nálezů, všechny ověřené a opravené: Antigravity ve výběru
  a v dohodě, OpenCode zadává Claude, kontrolu Astrou nenahrazuje jiný model, pojmenované relace jen Codex a OpenCode
  (Antigravity přes `conversation_id`, úklid `agy conversations clean`), `codex exec --ephemeral` u jednorázového běhu,
  přesný popis `--dangerously-bypass-hook-trust`, kontrola odpovědi `thread/name/set` (vrací 0 i při chybě),
  `opencode models`; v profilu pryč sudo, okno hooku, `! …` a odkazy na vyřazené sekce, zůstal zákaz ukládat pravidla
  do paměti Claude a „Utrácení a volby“, Second Brain s `pravidla` a `pravidla(cast="zapis")`; skript snese mezeru
  před nadpisem a vyřadí i pokračování odrážky.

### Od 0.26.0: dílna zrušená (Marek 13. 12. 2026)

Marek: „Dílna je za mě obsolet. A je k ničemu. … dílnu bych úplně zrušil z našeho workflowu.“

- `pravidla.txt`: sekce „Dílna“ odstraněna, z výčtu agentů v „Kdo deleguje“ a z „Utrácení a volby“ zmínka o dílně pryč.
  `codex/AGENTS.md` ani pokyny ChatGPT dílnu nezmiňovaly.
- `pretool-guard.py`: `zadej_ukol` dílny (`…D_lna__zadej_ukol`, `mcp__dilna__zadej_ukol`) se vždy zamítne s důvodem,
  i podle dohody o agentech, dokud je konektor dílny v účtu připojený. Dohoda o agentech dílnu dál nepočítá.
- Profil claude.ai: znovu vložit (od 0.27.0 výtah `claude-ai/profil.py`).

### Od 0.25.0: každý projekt má git, projekt sám vratnost nedokládá (Marek 13. 12. 2026)

**Proč:** křížová kontrola Codexem (13. 12. 2026) ukázala, že strážce bral cestu ve složce projektu (`CLAUDE_PROJECT_DIR`, cwd) za vratnou i bez gitu: session spuštěná v `~/ai-agents/claude` by pustila `rm -rf ~/ai-agents/claude/<podprojekt>`. Marek: „git musí být pro každý projekt. Hotovo, tečka. … při první nějaké interakci se mě zeptá ten agent na git. A udělá init.“

- `pretool-guard.py`, `reversible()`: složka projektu už není sama vratná; v projektu platí jen `git_clean` (sledované a čisté v gitu). Mazání nebo přepis necommitnutého souboru v projektu = okno (bez obsluhy, v Codexu a v agy `deny`). Dočasná místa (`/tmp`, scratchpad, `~/.cache`) beze změny.
- Pravidla (`pravidla.txt`, `codex/AGENTS.md`, sekce Git): každý projekt má git; bez něj se agent při první práci zeptá a po Markově ano udělá `git init`.
- Testy: pět případů „v projektu“ v `tests/test-hooks.py` čeká nově okno (projekt bez gitu), Codex `deny`.
- Současně `chatgpt/vlastni-pokyny.md`: pravidlo o výpočtech v rozvolněné podobě (u Marka; cloudové prostředí chatu po jeho ano do konce konverzace); velké pole zkráceno na 1 489 znaků.

### Od 0.24.0: Antigravity CLI (`agy`) (Marek 13. 12. 2026)

**Proč:** Marek chce používat i Antigravity od Googlu a jeho modely (Gemini 4 Hydrogen, Neon, Carbon; v agy i Claude Opus a Sonnet s kvótou předplatného Google). Bez pluginu agy běžel bez Markových pravidel a bez strážce (`~/.gemini/AGENTS.md` ani `~/.gemini/config/hooks.json` neexistovaly) a v režimu `auto` (výchozí pro `agy -p`, `enableTerminalSandbox` false) pouštěl příkazy bez ptaní. Marek k podmínkám Googlu (používá interakce k vývoji modelů, výjimka jen tarify Team): do Antigravity jen méně důležitá práce, hlavně kódování.

- **Nativní plugin agy** v témže repu: `.antigravity-plugin/plugin.json` (má přednost před `.claude-plugin`), `hooks.json` v kořeni repa (agy čte hooky jen odtud), `rules/AGENTS.md` = odkaz na `codex/AGENTS.md` (agy při instalaci odkaz rozbalí do kopie), skilly ze `skilly/`. Instalace: `agy plugin install <cesta k repu>`; agy plugin zkopíruje do `~/.gemini/config/plugins/marek-cc-hooks`.
- **Aktualizace:** agy místní instalaci sám neobnovuje. `pravidla-start.sh` (SessionStart v Claude Code) ji na pozadí přeinstaluje z běžící verze pluginu, když se manifest liší; kde plugin v agy není, nic neinstaluje.
- **Strážce:** `hooks/agy-guard.py` hlídá `run_command`, `write_file`, `edit_file` a `read_file` týmž `pretool-guard.py`. Chování agy 1.5.30 ověřené testovacím pluginem 13. 12. 2026: `deny` akci zastaví a agent vidí důvod; `ask` v režimu `auto` příkaz spustí bez ptaní, proto převodník riziko vrací jako `deny` s radou (jako Codex); prázdný výstup i pád hooku akci nezastaví. Přepis agy má jiný tvar, okno „bez obsluhy“ se tu nepočítá. Ostatní nástroje (MCP, web, subagenti) strážce nehodnotí.
- **Chráněné místo** (u všech klientů): `~/.gemini/AGENTS.md`, `GEMINI.md`, `~/.gemini/config/{AGENTS.md,GEMINI.md,hooks.json,rules,plugins}` a `~/.gemini/antigravity-cli/settings.json`.
- **Dohoda o agentech:** `agy -p`/`--print`/`--prompt` je spuštění agenta jako `claude -p`; bez `--model` deny. Volné rodiny navíc `hydrogen` a `neon` (výchozí `VOLNE` i Markův `agenti.json`), Carbon a Claude Opus v agy jen podle dohody.
- **Pravidla:** `pravidla.txt` (Claude, Codex a ChatGPT: kdy Antigravity, které modely, příkaz, co mu neposílat) a `codex/AGENTS.md` (role Antigravity, `kdo` = `antigravity-<stroj>`).
- **Ověřeno:** `tests/test-agy.py` (7 testů), všechny dosavadní testy prošly; ostrý běh `agy -p` s Hydrogen Low: `rm -rf /mnt/…` zastaven s příkazem pro Marka, `echo` proběhl, agent tyká a vyjmenoval body seznamu „ano“ z pravidel.
- **Nepokryto:** nástroje MCP (`call_mcp_tool`) a subagenti agy (`invoke_subagent`, model v nich nejde určit), interaktivní `agy -i` (jako interaktivní `claude`), aktualizace na strojích bez Claude Code. Riziko je i v interaktivním agy `deny`.
- **0.24.2, opravy po křížové kontrole Codexem** (gpt-6.2-astra high, 13. 12. 2026, 11 nálezů): strážce, který nedá rozhodnutí (pád, prázdný nebo vadný výstup), = `deny` (v agy by akce prošla); relativní `Path` se vztahuje k `cwd` události a strážce běží v něm (hook sám běží v adresáři pluginu); `manage_task` `send_input` se posoudí jako příkaz; chráněné navíc `~/.gemini/config/mcp_config.json` (i jako tajemství), projektové `.agents/hooks.json` a `.agents/mcp_config.json`, v agy i nastavení Codexu; přesun předka chráněných míst agy (`mv ~/.gemini/config …`); `agy plugin|mcp install/uninstall/…` = riziko; aktualizace v `pravidla-start.sh` jen na novější verzi nebo když chybí strážce (starší session nepřepíše novější instalaci). Přijaté beze změny: projekt (cwd, workspace) je vratný i v agy a dohoda se přičte i u zamítnutého složeného příkazu (obojí společné se strážcem Claude, viz 0.18.0); `neon`/`hydrogen` ve výchozích volných rodinách platí pro všechny klienty (v Claude a Codexu takový model neexistuje). Testy `tests/test-agy.py` 11.
- **0.24.4, kontrola oprav Codexem** (druhý běh gpt-6.2-astra high): filtr v `hooks.json` nově bere i `manage_task` (bez něj se `send_input` k převodníku vůbec nedostal); strážce se volá s `MAREK_HOOK_ALLOW=on` (mlčení = porucha); cesta jde strážci, jak ji agy poslal, a strážce běží v `cwd` události (vzory v `tajne.txt` vidí i relativní zápis); vadný `updatedInput` = porucha; přesun adresáře `.agents` = riziko; `agy plugin install --help` projde; aktualizace v `pravidla-start.sh` čte verzi jako JSON, novější instalaci nepřepíše nikdy, stejnou verzi přeinstaluje, když chybí `agy-guard.py`, `pretool-guard.py` nebo `hooks.json` nebo se liší manifest. Testy `tests/test-agy.py` 15, `tests/test-agy-aktualizace.sh` 8 případů.

### Od 0.23.0: skill `media` a pravidlo médií pro Codex a OpenCode (Marek 13. 12. 2026)

**Proč:** Marek chce, aby Claude Code, Codex i OpenCode uměli lokálně stříhat, pracovat se zvukem, renderovat v Blenderu, převádět modely z FreeCADu a generovat přes Studio („codec jak Open Code, tak codec vědět, jak má třeba používat Blender, lokálně“). OpenCode podle Marka nemá volat generátory Studia, „protože sám sebe by si pak vyhodil z paměti“.

- `skilly/media/SKILL.md`: kdy který nástroj, Blender a FreeCAD jako Flatpak bez okna (vlastní `/tmp`, absolutní cesty ke skriptům, Cycles jen procesor, EEVEE na grafice), FreeCAD → Blender skripty z projektu `/home/marek/Projekty/media-nastroje`, MCP server `studio` (výroba až po Markově ano, OpenCode jen předčítání a přepis). Inventura nástrojů a pasti žijí v README toho projektu, skill na ně odkazuje.
- `codex/AGENTS.md`: nová sekce „Média“ (dvě odrážky).
- Claude Code skill dostane přes účet claude.ai (`bash skilly/zabal.sh`, Marek nahraje).
- Ověřeno 13. 12. 2026: Codex (gpt-6.2-sol) i OpenCode (qwen4-35b-a3b na Chytrolinu) podle skillu sami vyrenderovali scénu v Blenderu EEVEE (Codex 60 s celkem, OpenCode 127 s), oba použili `--filesystem` a absolutní cestu ke skriptu.
- 0.24.1: pravidlo „výpočty lokálně na Markových strojích, nikdy v cloudovém pracovním prostoru chatu“ v `pravidla.txt` i `codex/AGENTS.md` (Marek 13. 12. 2026: „Pravidlo o lokálních výpočtech zapiš do pluginu“).
- 0.24.3: pravidlo zmírněno: když místní stroj nebo služba nejsou k dispozici, agent řekne, co nejde a co má v cloudu, a po Markově ano smí cloudové nástroje používat do konce session (Marek 13. 12. 2026: „my nemůžeme být odkázáni na to, že něco nefunguje … měl by to nahlásit … a já to schválím, alebo ne“).
- 0.23.1: výchozí render EEVEE (Marek: „to je obrovský rozdíl … časový. A kvalita … stejná“), studiové pozadí.

### Od 0.22.0: pravidla se načítají celá, i subagentům a v Codexu (Marek 11. 12. 2026)

**Proč:** Marek: „paměť ti prostě se nedíváš, zapomínáš“ – pravidla se opakovaně nedodržovala. Příčina ověřená 11. 12. 2026:
- Claude Code z hooku vloží nejvýš 10 000 znaků; delší výstup uloží do souboru a session dostane jen 2 kB náhledu
  („Output too large (15.2KB) … Preview (first 2KB)“). `pravidla.txt` mělo 15 700 znaků, takže každá session znala jen
  Komunikaci, Dokumentaci a začátek „Nevymýšlej si“; schvalování, delegování ani úklid do `/tmp` neviděla.
- Subagent výstup SessionStart nedostane (dokumentace sub-agents, „What loads at startup“), paměť taky ne.
- Codex výstup hooku zkrátil („truncated output (original token count: 2977)“, prostředek chyběl) a po každé
  aktualizaci pluginu hooky nespustil, dokud je někdo neschválí („SessionStart Failed“ v `codex exec`).

**Řešení:** `pravidla-start.sh` pravidla nevypisuje, ale zapíše do souboru, který aplikace načte sama a celý:
`~/.claude/rules/marek-cc-hooks.md` (pravidla bez `paths` se načítají při každém startu v každém projektu) a
`~/.codex/AGENTS.md`. Soubor nese značku „Spravuje plugin marek-cc-hooks“; cizí soubor bez značky se nepřepíše a hook
pak pošle pravidla postaru na výstup. Na výstupu zůstává jen připomínka po zhuštění.

**Ověřeno 11. 12. 2026** (`claude -p --model haiku` bez nástrojů, kontrolní věta na konci souboru):
hlavní session v `~/ai-agents/claude` i ve složce v `/tmp` odcitovala konec souboru; subagent taky (v jeho přepisu příloha
`instructions` s celým souborem, 15 750 znaků); soubor přepsaný hookem SessionStart vidí už ta session, kterou hook
spustil; po `/compact` se načte znovu z disku (nová verze). Codex (`codex exec`, hooky neschválené, tedy Failed)
odcitoval z `~/.codex/AGENTS.md` odrážku o dočasných souborech i kontrolní větu na konci.

### Od 0.22.5: nalezený nesoulad textu se opravuje hned (Marek 11. 12. 2026)

Agent našel zastaralý profil a manifest produkce na Chytrolinu a jen je nabídl k opravě; Marek: „Tak to byl kdo, Duch svatý, kdo to opraví místo tebe?“
Proto `pravidla.txt`: text, který neodpovídá realitě, se opraví hned a oznámí, nenabízí se. A nasazení na stroji s vlastním
záznamem stavu (manifest, sestava, kontrola odchylky) se zapíše i tam, ne jen do projektu, z něhož změna přišla. Totéž v `codex/AGENTS.md`.
Profil claude.ai (vložená kopie `pravidla.txt`) tuto změnu nemá, dokud ho Marek znovu nevloží.

### Od 0.22.4: číslovaná záloha je vratný přepis (fedoraNTB 11. 12. 2026)

Strážce se ptal i na `cp --backup=numbered unit ~/.config/containers/systemd/…` při Markem schváleném nasazení na
Chytrolinu, ačkoli tutéž volbu sám radí v důvodu zamítnutí. Výjimku pro zálohy zrušila křížová kontrola 0.19.0
s tím, že `VERSION_CONTROL=off` zálohy vypne; to platí jen pro samotné `-b`. Výslovný způsob `--backup=numbered`
zálohuje i při `VERSION_CONTROL=off` (ověřeno na GNU coreutils 9.10: vznikl `c.~1~`). Proto `cp`/`mv`/`install`
s `--backup=numbered` nebo `--backup=t` přepisují bez okna (stará verze zůstane jako `soubor.~N~`). Okno zůstává
u `-b` (i ve shluku jako `-ab`), u `--backup=simple`/`never` (přepíše starší zálohu `soubor~`), u `--backup=none`/`off`
a když je vedle číslované zálohy jiná volba zálohy.

### Od 0.22.1: Markova pravidla z paměti Claude v pravidlech pluginu (Marek 11. 12. 2026)

Paměť Claude Code (`~/.claude/projects/<projekt>/memory/`) se načítá jen jako jednořádkový index, plné znění si model
musí přečíst sám a subagenti, Codex ani OpenCode ji nevidí. Obecná pravidla, která tam Marek za půl roku nadiktoval,
jsou proto stručně (jedna odrážka na pravidlo) v `pravidla.txt` a ta, která se týkají i Codexu a OpenCode, v
`codex/AGENTS.md`: tykání a bez omlouvání, stav nasazení první větou, chování místo názvu volby, příkaz pro jiný stroj
přes `ssh -t`, °C, nekázat; čísla jen změřená, znovu ověřit, vestavěné řešení a karta modelu, nový vstup; testy
v milníku a skutečná práce; oprava báze po změně; doslovné přesměrování, jasný pokyn, jeden úkol, celé řešení
a pilot natrvalo, úsporně, nic natvrdo a pohled uživatele, inventura dat, SSH klíč; ukončit agenta, delegovat měření,
překrývat čekání, OpenCode a zkoušky skillů na Opusu a Solu; git repo a konkrétní soubory v commitu.
V paměti zůstávají jen odkazy na stav projektů. Od 0.22.2 pravidlo (sekce Deník do projektu): nové Markovo pravidlo
nepatří do paměti, ale do `pravidla.txt` (obecné) nebo do `CLAUDE.md` projektu.

### Od 0.21.1: dočasné soubory jen ve scratchpadu nebo v /tmp (Marek 11. 12. 2026)

Subagent si na Chytrolinu založil pracovní složku `~/stt-pilot-scratch` a při úklidu musel Marek potvrzovat okno
nevratného mazání („ve Scratchpadu mě to přece nezajímá“, „A to samé v tempu“, „ať to platí pro celý účet, pro všechny
agenty“). Strážce mazání v `/tmp` a ve scratchpadu už povoluje (i přes `ssh stroj rm -rf /tmp/…`), chybělo pravidlo,
kam dočasné soubory patří. `pravidla.txt` i `codex/AGENTS.md` (Codex, OpenCode), sekce Samostatná práce a schválení:
dočasné soubory jen ve scratchpadu nebo v `/tmp/<úloha>`, i na jiném stroji, úklid jednoduchým `rm -rf /tmp/<úloha>`.
Profil claude.ai (chat, Cowork) pravidlo nedostal: nepracuje na Markových strojích ani přes ssh.

### Od 0.21.0: vlastní skilly v repu, pravidla i pro OpenCode (rozhodnutí Marka, 11. 12. 2026)

**Proč:** Marek chce, aby se Claude Code, Codex a OpenCode chovaly stejně („všechny pluginy a všechny skilly
zarovnané“). Do 0.20.3 byla jediná verze vlastních skillů kopie v účtu claude.ai (bez gitu), Codex měl jen ručně
nakopírovaný `humanizer-cs` a OpenCode neměl žádná pravidla.

**Skilly:** jediný zdroj je repo pluginu.
- `skilly/<jméno>/`: handoff, humanizer-cs, media (od 0.23.0), optimize-task, uklid-docs, vytah. Codex je načte s pluginem
  (`.codex-plugin/plugin.json`, pole `"skills": "./skilly/"`, stejně jako plugin `visualize` od OpenAI) na každém
  stroji, kde má plugin. Claude plugin složku `skilly/` nenačítá (načítá jen `skills/`), takže v Claude Code
  nevzniknou dvojice se skilly z účtu.
- `skilly-claude/<jméno>/`: kosik-nakup. Potřebuje konektor Košík, který mají jen aplikace Claude, proto do Codexu nejde.
- Skilly, které spouští jen uživatel (`disable-model-invocation: true` pro Claude), mají pro Codex
  `agents/openai.yaml` s `policy.allow_implicit_invocation: false` (formát podle systémového skillu
  `skill-creator` Codexu, `references/openai_yaml.md`).
- Do claude.ai (Claude Code přes účet, chat, Cowork) se nahrávají ručně, účet nemá rozhraní pro nahrání z příkazové
  řádky: `bash skilly/zabal.sh` zabalí zipy `<jméno>-<datum>.zip` do `~/Archiv/skilly-k-nahrani/` (bez `agents/`,
  existující zip nepřepíše), Marek je nahraje v Customize → Skills.
- OpenCode bere vlastní skilly přímo z klonu repa: v `~/.config/opencode/opencode.jsonc`
  `"skills": { "paths": ["/home/marek/cc-hooks-plugin/skilly"] }`. Skilly nahrané do účtu claude.ai se od
  11. 12. 2026 rozvážejí jako pluginy do `~/.claude/plugins/synced/…`, kam OpenCode nehledá (z účtu vidí jen
  skilly Anthropicu v `~/.claude/skills/synced/`). `kosik-nakup` leží v `skilly-claude/`, do OpenCode se nedostane.
  Ověřeno 11. 12. 2026 výpisem `GET /api/skill` z `opencode serve`: handoff, humanizer-cs, optimize-task,
  uklid-docs a vytah s cestou do repa, kosik-nakup chybí.
- Přechod ze staré ruční instalace: `~/.agents/skills/humanizer-cs` odstranit (přesunout do `~/Archiv`), jinak ho
  Codex nabízí dvakrát (`humanizer-cs` a `marek-cc-hooks:humanizer-cs`, ověřeno `codex debug prompt-input`).
- Úprava skillu: změnit v repu, commit, push, zabalit a dát Markovi nahrát. Kopie rozvezené z účtu
  (`~/.claude/plugins/synced/…/<jméno>~gN/`) se neupravují, přepíše je synchronizace účtu.

**Pravidla pro OpenCode:** `codex/AGENTS.md` je napsaný obecně pro agenty mimo Claude (Codex i OpenCode). OpenCode
ho stahuje při startu z GitHubu, v `~/.config/opencode/opencode.jsonc`:

```jsonc
"instructions": ["https://raw.githubusercontent.com/CZIceman/cc-hooks-plugin/main/codex/AGENTS.md"]
```

(dokumentace OpenCode: http(s) adresa v `instructions`, limit stažení 5 s). Aktualizuje se tedy sám jako Codex.
Strážce (hooky) OpenCode zatím nemá; rozhodnutí odložil Marek 11. 12. 2026.

### Od 0.20.1: jeden seznam toho, co čeká na Markovo „ano“ (rozhodnutí Marka, 11. 12. 2026)

`pravidla.txt` říkalo „nasazení … na ně se neptej“, paměť na notebooku „každé nasazení až po ano, i obecně“; model si
musel pokaždé domýšlet, které platí (nález 14 auditu v `~/ai-agents/claude/unhobbling-audit/`). Sekce „Samostatná práce“ je nově
„Samostatná práce a schválení“: schválené dokončit sám (technické detaily, kód, testy, commit, push); na „ano“ čeká jen
šest druhů akcí (nasazení a zásah do běžícího systému nebo zařízení, změna techniky proti plánu, odstranění nebo přesun
existujícího, výroba a generování, zápis výsledku měření, útrata); výslovně, co „ano“ není (otázka, nápad, „rozhodni“,
„navrhni“). Obsah pravidel Marek zná z paměti (listopad až prosinec 2026), mění se jen to, že je na jednom místě a pro
všechny stroje. Od 0.20.2 stejná sekce i v `codex/AGENTS.md` (jen odkaz na dohodu o agentech míří do sekce Codexu
„Dlouhá práce a hlídání“). Smlouva subagenta a brána báze zůstávají u Codexu podle 0.20.0 beze změny: doporučení
Anthropicu platí pro modely Claude, ne GPT. Od 0.20.3 stejný seznam i v `chatgpt/vlastni-pokyny.md` (velké pole) a role
Codexu popisuje zadání od Claude podle 0.20.0 (cíl, HOTOVO, PŘI CHYBĚ).

### Od 0.20.0: méně předepsaného postupu podle Anthropicu (rozhodnutí Marka, 11. 12. 2026)

Podklad: článek Anthropicu „Unhobbling agent harnesses“ (Lance Martin, 8. 12. 2026) a audit podle návodů `prompt-audit` a
`harness-audit` ze skillu `claude-api` (zpráva a návrh: `~/ai-agents/claude/unhobbling-audit/`). Článek doporučuje vypustit kontroly po
každém kroku, pevně předepsaný postup a povinné náležitosti delegace, protože současné modely je dělají samy nebo je
harness dělá za ně; pojistky hranic a schválení zůstávají. Marek schválil bod 1 auditu (dohled a brána báze).

- **Brána báze jen pro Codex.** `pretool-guard.py` u Claude už nezamítá nástroje, dokud session nezavolá `pravidla`.
  Pokyn hledat v bázi dává SessionStart (`baze-start.sh`) i s důvodem; zamítnutí přidávalo jen kolo navíc (v session
  11. 12. zamítlo WebSearch a načtení stránky). U Codexu (modely GPT, mimo doporučení Anthropicu) zůstává beze změny.
  Brzda zápisu do báze zůstává u obou.
- **Subagent bez smlouvy.** `Agent` už nemusí mít `HOTOVO:` a `PŘI CHYBĚ:`. `run_in_background: false` dál `deny` a
  chybějící parametr se dál doplní na `true`. Zadání jiné session (`SendMessage` nad 300 znaků) štítky mít musí dál: z nich
  dohled vede knihu otevřených zadání; zpráva vlastnímu subagentovi (`recipient_kind` `agent` nebo ID `a` + 16 hex) je
  nepotřebuje. Kratší zadání (do 300 znaků) hook nekontroluje a bez `HOTOVO:` ho dohled nevidí (tak to bylo i dřív);
  pravidlo štítky žádá u každého. Codex (`spawn_agent`) beze změny.
- **Stop blokuje jen zadání jiné session bez budíku.** Subagenty a příkazy na pozadí sleduje Claude Code a po skončení tah
  probudí (popis nástroje `ScheduleWakeup`: „Do NOT schedule a short-interval wakeup to poll for background work you
  started“). Kniha je (a), (b) eviduje dál, `dohled-start.py` je po restartu ohlásí (restart je ukončí, to model sám nepozná).
  Budík `dohled-start.py` připomene jen u zadání jiné session po `resume`: restart staré budíky zrušil, ale v přepisu dál
  vypadají aktivní, takže by Stop mlčel. Kniha nově čte všechna souběžná volání v jedné zprávě (dřív jen první nástroj,
  např. `Agent` a `SendMessage` v jedné zprávě evidovala jen agenta; našla křížová kontrola).
- **`pravidla.txt`, „Kdo deleguje, ten hlídá“:** zadání podřízenému = cíl, podle čeho pozná hotovo, co smí při chybě;
  zmizely ODHAD, SIGNÁL, povinné pozadí, budík u každé delegace a kontrola výstupního souboru přes `stat`. Budík zůstává
  pro práci, o které Claude Code neví (zadání jiné session, proces na jiném stroji).
- `codex/AGENTS.md` a `chatgpt/vlastni-pokyny.md` se nemění (jiné modely).
- Ověřeno: `tests/test-hooks.py` 381/381, `test-dohled.py` 70/70, `test-stop.py`, `test-codex-parita.py` 13/13, `test-ack.py`,
  `test-statusline-start.py` bez chyb. **Neověřeno živě:** chování v session po aktualizaci pluginu.

### Od 0.19.2: pojmenované relace Codexu a OpenCode (Marek, 10. 12. 2026)

Pravidla (oddíl „Claude, Codex a ChatGPT“) popisují, jak si Claude sám založí relaci Codexu nebo OpenCode se jménem
`ses_claude_<session>_<úkol>`, pokračuje v ní příkazem na pozadí (konec kola ho probudí) a jak se k ní Marek připojí
(`codex resume <jméno>`, `opencode --session <jméno>`). Codex jméno z příkazové řádky nenastaví, dělá se přes
`codex app-server` metodou `thread/name/set`. Ověřeno 10. 12. 2026 v session studio (Codex CLI 0.171.0, app-server
0.175.0, OpenCode s Qwen4 na Chytrolinu): založení, jméno, pokračování podle jména, paměť relace; Marek se k relaci
připojil přes ID a viděl její obsah, připojení podle jména zatím neověřeno. Důvod: Marek nechce, aby Claude
na delegaci čekal na něj („představ si, že … já u toho nebudu“), a chce relace podle jména, ne podle ID.

### Od 0.19.1: přesměrování do neznámé cesty bez okna (Marek, 10. 12. 2026)

`> "$(basename $f)"`, `> $X/soubor` a podobně (cíl `>`/`>|` s neznámou hodnotou) už neotvírají Markovi okno. Hook vrátí
`deny` s návodem: cíl napsat doslovnou cestou, vypočtenou cestu nejdřív vypsat a pak zapsat doslova. Agent si příkaz
přepíše sám. Když je v příkazu i jiný rizikový nález, okno zůstává (Marek rozhodne o celku). Připojení `>>` se nehlídá
jako dosud. Důvod: v session studio Marek dvakrát za sebou potvrzoval stahování souborů do scratchpadu („to už mi to fakt
sere… omezuješ mi v práci… řešíme už měsíc“). Testy: `tests/test-hooks.py`, případy „0.19.1“.

### Od 0.19.0: okno jen když je Marek u práce (rozhodnutí Marka, 10. 12. 2026)

Okno oprávnění nemá časový limit. Když u něj nikdo není, práce stojí: 10. 12. 2026 čekalo noční nasazení 5 h 7 min na
`cp` quadletu přes ssh, 15. 11. jiné okno 16,8 h, 13. 11. 12,5 h a 4,8 h. Marek: „Já chci, aby to pracovalo automaticky
na pozadí“, hranice „automaticky podle 10 minut“.

- **Kdy se okno neotevře:** poslední Markova zpráva v přepisu session je starší než 10 minut. Hook pak místo `ask`
  vrátí `deny` s původním důvodem a radou (udělat to vratně: `cp -n`, `mv -n`, `--backup=numbered`, jiné jméno, cíl
  v `/tmp` nebo v projektu; nebo krok odložit a uvést v hlášení). Pojistky (data, tajemství, nastavení) platí dál,
  jen se nečeká. Po Markově další zprávě se u téže akce okno zase otevře.
- **Jak se pozná Markova zpráva:** řádek přepisu `type: "user"` s `origin.kind: "human"` mimo vedlejší řetězec
  (ověřeno na Claude Code 2.1.337). Budíky, zprávy jiných agentů, oznámení úloh a výsledky nástrojů tuto značku nemají.
  Časy řádků v přepisu nejsou seřazené (po zhuštění se vracejí i o hodiny), proto se hledá jakákoli Markova zpráva
  mladší než hranice v celém přepisu, jen když jde o rizikovou akci (přepis 359 MB: 1,0 s, 24 MB paměti). Trvá-li čtení
  déle než 5 s (limit hooku je 10 s), okno se otevře jako dřív.
- **Režim „odcházím“:** když Marek ohlásí odchod (jde spát, odchází od počítače), agent spustí v Bash samotný příkaz
  `marek-bez-obsluhy` (pokyn v `pravidla.txt`). Hook si zapíše čas do `$XDG_RUNTIME_DIR/marek-hooks-<uid>/bez-obsluhy-<otisk
  ID session>` (soukromá složka, zápis přes dočasný soubor a `os.replace`, odkaz se nenásleduje) a příkaz nahradí hlášením
  (`updatedInput`, žádný program se nespouští). Od té chvíle se počítá jen Markova zpráva ostře novější než zápis, takže
  okna se zamítají hned, bez čekání na hranici. Při `MAREK_OBSLUHA_MIN=off` nebo bez ID session hlášení řekne, že režim
  zapnutý není. Další Markova zpráva režim zruší. Příkaz
  s čímkoli navíc (`marek-bez-obsluhy; rm …`) se posuzuje normálně. Důvod: přehrání ukázalo, že 8 z 12 dlouhých čekání
  začalo do 10 minut po Markově zprávě, po které odešel.
- **Markův klik v okně se za přítomnost nepočítá** (výsledek nástroje s `permissionDecision.source: "user_temporary"`):
  přehrání s ním zamítlo místo 4 dlouhých čekání jen 2, protože Marek často odklepne okno a odejde (15. 11. pak čekalo
  další okno 16,8 h). Totéž platí pro odpověď ve výběrovém okně.
- **Nastavení:** `MAREK_OBSLUHA_MIN` = hranice v minutách (výchozí 10), `off` = vždy okno jako do 0.18.0 (vypne i režim
  „odcházím“). Neplatná hodnota = výchozí hranice a poznámka v důvodu zamítnutí.
- **Když to nejde určit:** přepis chybí nebo nejde číst = okno jako dřív. Přepis bez Markovy zprávy = bez obsluhy.
- **Přepis beze ztráty se neptá vůbec:** `cp`/`mv` s `-n` nebo `--no-clobber`, když jsou všechny ostatní volby jen
  z krátkého seznamu bez hodnoty (`-v`, u `cp` i `-a -r -R -p`) a cíl je určený. Cokoli jiného (`-i`, `-f`, `-u`, `--update`,
  `-S`, `-t`, `--`, neznámá proměnná v cíli) rozhodne běžná kontrola. Samotné `-b` výjimku nedává
  (`VERSION_CONTROL=off` ho vypne); výslovné `--backup=numbered` (nebo `=t`) u `cp`/`mv`/`install` ano, viz 0.22.4. Zápis do nastavení Claude a klíčů se ptá dál i s `-n`.
- **Codex:** beze změny (okno tam hook nikdy neotvíral, `ask` je `deny`); přepis beze ztráty platí i pro něj.

**Přehrání na 237 oknech z 20 session notebooku (do 10. 12. 2026):** 12 oken čekalo déle než 10 minut; 4 z nich by
0.19.0 zamítla hned (16,8 h, 5,1 h, 4,8 h a 35 min), 8 by otevřela dál, protože Marek psal méně než 10 minut předtím
(nejdelší 12,5 h, ostatní 11–41 min). Z 225 oken vyřízených do 10 minut by 31 zamítla hned (Marek u práce byl,
ale déle než 10 minut nepsal).

**Co to nepokrývá:** okno do 10 minut po Markově zprávě, po které odešel bez ohlášení (viz přehrání), a výběrové okno
`AskUserQuestion` nebo plán (`ExitPlanMode`), u kterých hook mlčí. **Neověřeno:** který přepis dostane hook
u subagenta (vlastní bez Markovy zprávy = vždy bez obsluhy) a značka `origin` v jiných verzích Claude Code
(bez ní je každé okno zamítnuté; pozná se podle textu zamítnutí, vypnout jde `MAREK_OBSLUHA_MIN=off`).

### Potvrzování zpráv od jiných agentů (od 0.7.0)

Přes Remote Control (`SendMessage`/`ListAgents`) nechodí potvrzení o přečtení, odesílatel neví, zda zpráva dorazila.
`ack-guard.py` (UserPromptSubmit) zprávu pozná a agentovi vloží pokyn odpovědět odesílateli (`to` = `from`)
jedním řádkem `[ACK] Přijato HH:MM, zpracovávám.` Potvrzení **neznamená souhlas ani splnění**: souhlas přes jiného agenta
není souhlas člověka. Zpráva obsahující `[ACK]` se nepotvrzuje (žádný ping-pong).

**Neověřeno (28. 10. 2026):** jakou událostí a v jakém tvaru příchozí `SendMessage` do session dorazí a zda ho
`UserPromptSubmit` vůbec uvidí. Výchozí vzor (`<… from="jméno" …>`) je předpoklad podle báze („atribut `from` příchozí
zprávy“). Postup ověření na reálné zprávě:
1. v session spustit s `MAREK_ACK_CAPTURE=1` a poslat jí zprávu od jiné session;
2. přečíst `$XDG_RUNTIME_DIR/marek-hooks/ack-capture.jsonl` (začátek promptu, nalezený `from`; tmpfs, zaniká s restartem);
3. nevidí-li hook zprávu nebo má jiný tvar, doplnit vzor v `~/.config/marek-hooks/ack.json`
   (`{"enabled": true, "patterns": ["…(?P<from>…)…"]}`), případně zvolit jinou událost.

Trvale běžící agenti startují s `--settings '{"disableAllHooks": true}'` (báze); v nich plugin neběží a potvrzování
tam nefunguje. Pro ně by pravidlo patřilo do jejich vlastního `CLAUDE.md`.

**ntfy:** `hooks/ntfy-ack.py <klíč>` pošle `[ACK] Přijato HH:MM` na tajný topic z `~/.config/marek-hooks/ntfy.json`
(`{"server": "https://ntfy.lumatech.cz", "topics": {"<klíč>": "<topic ≥ 26 znaků [a-z0-9]>"}}`, práva 600, mimo repo).
Server je otevřený a bezpečnost stojí na tajném jménu topicu (báze: `znalosti/site/ntfy-lumatech-server.md`), proto se
topic nikdy nevypisuje, neloguje ani neukládá do repa či báze. Hook ho zapojí, až je v `ack.json` klíč `ntfy_patterns`
(regex s pojmenovanou skupinou `klic`); do té doby je ntfy větev vypnutá, protože tvar příchozích ntfy zpráv není znám.
Test odeslání: `MAREK_TEST_NET=1 python3 tests/test-ack.py` (náhodný testovací topic, 12 h na serveru).

Testy bez modelu: `python3 tests/test-hooks.py`, `python3 tests/test-stop.py`, `python3 tests/test-ack.py`, `python3 tests/test-dohled.py`, `python3 tests/test-statusline-start.py`.

Vrácení: obnovit verzi 0.7.0 (commit `f1d458b`), 0.6.0 (commit `e9f00ca`, dotazy jako dřív) nebo 0.5.1 (commit `af41bd2`) a marketplace.
Nouzově odeber `PreToolUse`, `Stop` a `UserPromptSubmit` z `hooks/hooks.json`.

## Codex (od 0.17.0: nativní plugin)

**Proč (Marek, 22. 11. 2026):** Codex má být samostatný, nezávislý na Claude Code a sám se aktualizovat.
0.14.0–0.16.1 instaloval pravidla a hooky do `~/.codex` plugin pro Claude (SessionStart `codex-start.py`,
nebo ručně `--install` z klonu repa); bez běžícího Claude Code se Codex neaktualizoval.

**Jak:** Codex 0.171.0 umí pluginy z Git marketplace i s hooky (zdroj `codex-rs/core-plugins/src/manifest.rs`,
pole `hooks`) a marketplace z Gitu při každém startu na pozadí sám aktualizuje (`manager.rs`,
`plugins-marketplace-auto-upgrade`, `PluginGitMode::Automatic`). Manifest hledá v pořadí `.codex-plugin/plugin.json`,
`.claude-plugin/plugin.json`, `.cursor-plugin/plugin.json` (`exec-server-protocol/src/protocol.rs`), marketplace čte i z `.claude-plugin/marketplace.json`.
Repo je proto plugin pro oba klienty: Claude čte `.claude-plugin/plugin.json` a `hooks/hooks.json`, Codex
`.codex-plugin/plugin.json` a `hooks/codex-hooks.json`. Skripty jsou společné, Codex je spouští s `MAREK_HOOK_KLIENT=codex`
přes `${PLUGIN_ROOT}` (Codex nastavuje hookům pluginu `PLUGIN_ROOT` i `CLAUDE_PLUGIN_ROOT`, `hooks/src/engine/discovery.rs`). Verze v obou manifestech je stejná.

**Instalace (na každém stroji jednou, bez Claude Code):**

```sh
codex plugin marketplace add CZIceman/cc-hooks-plugin
codex plugin add marek-cc-hooks@marek-hooks
```

Pak nová relace Codexu: schválit hooky pluginu (okno „Hooks need review“ → „Trust all and continue“, nebo `/hooks`);
neschválené hooky neběží. Další verze stáhne Codex sám při startu; změněné hooky chtějí nové schválení.
Ruční aktualizace: `codex plugin marketplace upgrade marek-hooks`. Báze Second Brain se v Codexu připojuje zvlášť (viz výše).

**Pravidla** (od 0.22.0) zapisuje hook `pravidla-start.sh` do `~/.codex/AGENTS.md`: `codex/AGENTS.md` (bez řádku
s komentářem) + místní doplněk `~/.config/marek-hooks/codex-mistni.md`, se značkou „Spravuje plugin marek-cc-hooks“.
Zapisuje ho hook Codexu i hook Claude Code na stejném stroji, takže pravidla jsou aktuální, i když hooky Codexu čekají
na schválení. Ruční `~/.codex/AGENTS.md` (bez značky) se nepřepíše; hook pak pošle pravidla postaru jako výstup.
Do 0.21.1 je hook vkládal jako výstup: Codex ho zkrátil (prostředek chyběl) a bez schválení hooků nedostal nic.

**Úklid staré instalace (`hooks/codex-uklid.py`, SessionStart):** z `~/.codex/hooks.json` odebere jen naše záznamy
`env MAREK_HOOK_KLIENT=codex … <CODEX_HOME>/marek-hooks/…` (cizí zůstanou), smaže `~/.codex/AGENTS.md` se značkou
„Generuje plugin marek-cc-hooks“ (ruční soubor zůstane) a adresář `~/.codex/marek-hooks/`, ten až při dalším startu:
Codex načte `hooks.json` před hooky, takže v první relaci staré záznamy ještě běží (vedle nových) a jejich skripty
musí existovat. Ověřeno živě 22. 11. 2026 (Codex 0.171.0, izolovaný `CODEX_HOME`): první relace staré záznamy a
`AGENTS.md` odebrala (Codex ohlásil „The previously provided AGENTS.md instructions no longer apply“), druhá smazala
`marek-hooks/`; všechny tři hooky SessionStart `Completed`, v kontextu připomínka báze i pravidla, `rm ~/Dokumenty/…`
zamítnut s příkazem `!rm …` pro Marka. Claude plugin do `~/.codex` od 0.17.0 nesahá. Starší běžící session Claude
(do 0.16.1) ale při zhuštění kontextu starou instalaci znovu zapíšou; další start Codexu ji zase uklidí.

**Past:** výstup hooku SessionStart, který začíná `[` (nebo `{`), bere Codex jako JSON; když JSON není, hook skončí
„Failed“ a text se do kontextu nedostane. `baze-start.sh` proto v Codexu začíná `# Znalostní báze Second Brain`.

| Kdy | Chování Codexu |
|---|---|
| `SessionStart` | Připomene bázi. Při `compact` připomene `HANDOFF.md`, při obnově a zhuštění upozorní na otevřené delegace zaznamenané v přepisu. |
| `PreToolUse`, `PermissionRequest` | Bash, `apply_patch` a podporované souborové MCP nástroje používají stejná pravidla pro citlivé cesty. Strážce kontroluje i konfiguraci a přihlašovací soubory Codexu (`~/.codex/{AGENTS.md,auth.json,config.toml,hooks.json,marek-hooks,rules,plugins}` a `/etc/codex`). Codex z `PreToolUse` schvalovací okno nevyvolá, rizikovou akci proto zamítne. `PermissionRequest` schvaluje dosavadní nerizikové Bash případy. Od 0.18.0 platí i dohoda o agentech pro `codex exec` a `claude -p` v Bash (posuzuje a počítá jen `PreToolUse`). Ostatní typy ponechá Codexu. Kontrola se vztahuje na volání dostupná hookům a shell zkoumá jen jako text. |
| Brána a brzda báze | Úspěšné `pravidla` zaznamená `PostToolUse`. V izolovaném běhu Codexu 0.171.0 s testovacím MCP předal klient hooku jméno `mcp__second_brain__pravidla`. Brána uvolní práci po dvou zamítnutích. Brzda `zapis` zachovává stávající výjimky včetně opakovaného volání a nedostupného přepisu (viz výše). |
| `PreCompact` | Codex hookem neposkytuje instrukce modelu, který shrnuje. K navázání slouží `HANDOFF.md` a `SessionStart` po zhuštění. |
| `Stop` | Upozornění „hotovo“ bez ověření a commit bez dokumentace hlásí přes `systemMessage`. Je-li v přepisu známá otevřená delegace, požádá o pokračování a kontrolu podle ID. Pojistka proti opakování ponechává kontrolu na jeden pokus. |
| `UserPromptSubmit` | Při předání přes `codex queue` může zpráva nést níže uvedený obal pro ACK. Nativní zprávy mezi subagenty tímto hookem neprocházejí. |
| Stavová řádka | Použij nativní `/statusline`, např. kontext, pětihodinový a týdenní limit a větev Git. |
| Delegace | Subagent má smlouvu a rodič sleduje stav podle jeho ID. U příkazů zůstává k dispozici ID terminálové relace, pokud ho Codex uvede v přepisu. Stav dřívější delegace je při obnově nutné ověřit. V samotném CLI se neregistruje pravidelný budík. |

Pro místní předání přes textový vstup má obal první řádek
`<codex-peer from="UUID odesílatele" id="UUID zprávy">`, následuje text a
samostatný řádek `</codex-peer>`. Hook vloží pokyn k potvrzení `[ACK]` s ID původní
zprávy. Odeslání přes `codex queue` patří jen do výslovně povolené komunikace.
Tvrzený odesílatel v obalu sám neověřuje identitu. Zprávy přes ntfy se řídí místními
pravidly dané relace.

### 0.19.0

- **Okno jen když je Marek u práce** (rozhodnutí Marka 10. 12. 2026), viz
  [Od 0.19.0](#od-0190-okno-jen-když-je-marek-u-práce-rozhodnutí-marka-10-12-2026). Důvod: noční nasazení Studia
  stálo 5 h 7 min na okně u `ssh … cp` quadletu, který na cíli ani neexistoval.
- `pretool-guard.py`: `ask` se bez obsluhy (poslední Markova zpráva starší než `MAREK_OBSLUHA_MIN`, výchozí 10 min)
  mění na `deny` s důvodem a radou; režim „odcházím“ (příkaz `marek-bez-obsluhy`) zamítá hned až do další Markovy
  zprávy; `cp`/`mv` s `-n` (jen s jednoduchými volbami) jsou bez okna.
- `pravidla.txt`: sekce „Kdo deleguje, ten hlídá“ – při ohlášeném odchodu spustit `marek-bez-obsluhy`.
- Křížová kontrola Codexem (gpt-6.2-astra, effort high, 10. 12. 2026) našla 10 chyb, všechny platily a jsou opravené:
  výjimka pro zálohy (`VERSION_CONTROL=off`), rozbor voleb (`--update`, pozdější `-i`, hodnota volby jako přepínač),
  výjimka vypínala kontrolu cíle s neznámou proměnnou, zápis stavu následoval odkaz, limit 64 MB přehlédl čerstvou
  zprávu, jméno stavu z ořezaného ID se mohlo shodovat, `off` falešně hlásil zapnutí, zpráva ve stejný čas jako odchod
  rušila režim, opakované kopírování dlouhého řádku.
- Ověřeno: `tests/test-hooks.py` 383/383 (76 nových případů), ostatní sady beze změny; hook z klonu nad skutečným
  přepisem session po `marek-bez-obsluhy` zamítl `rm -rf ~/Hudba` hned. **Neověřeno živě:** chování v běžící session po aktualizaci pluginu.

### 0.18.0

- **Dohoda o agentech** (rozhodnutí Marka 6. 12. 2026), viz [Od 0.18.0](#od-0180-dohoda-o-agentech-rozhodnutí-marka-6-12-2026).
  Důvod: osm subagentů bez `model` zdědilo Fable a za čtvrt hodiny vyčerpalo pětihodinový limit (asi čtvrtinu týdenního).
- `pretool-guard.py`: agent bez výslovného modelu `deny`; volné modely projdou; drahé jen podle
  `~/.config/marek-hooks/agenti.json` (počítadlo `~/.local/state/marek-hooks/agenti-pocty.json`, řádek `systemMessage`),
  jinak `deny`, nikdy okno. Cesty: `Agent` (fork = model `fork`), `Workflow`, dílna, `claude -p` a `codex exec` v Bash.
  Bez vypínače. Obal `setsid` se nově rozbaluje jako `nohup`.
- Opravy po křížové kontrole (6. 12. 2026, před vydáním): rozbor Bash nově rozbalí `bash -lc`/`-ec`/`-c -l`, `ssh host
  příkaz` bez uvozovek (volby ssh jen před hostitelem), `timeout 1.5`, `stdbuf -o L`, `flock soubor …`, `$(…)` a `` `…` ``
  i v uvozovkách (vnitřek jako samostatný příkaz, na místě neznámá hodnota); `claude`/`codex` s nápovědou nebo verzí
  není spuštění; `-mX`, `-cmodel=X`, `--config=model=X`, `--fallback-model`, `codex review`; `Task` a `mcp__dilna__zadej_ukol`;
  selhání posouzení zavírá (viz výše). Ochrana: redirekce `>|` a `mv` předka chráněné cesty (`mv ~/.config …`) otevřou okno.
  **Změna výsledku i bez agentů** (porovnání se 7802ab4 na 95 příkazech): `ssh pve sed -i … /config/x.yaml` dřív `allow`
  (volby za hostitelem se zahazovaly), teď `ask`; `R=$(mktemp -d); rm -rf $R/x` dřív `allow` (token `);` slepil `rm`
  s předchozím příkazem), teď `ask` jako každé mazání cesty s neznámou proměnnou.
- `pravidla.txt`: model a počet agentů určuje dohoda (Kdo deleguje, Workflow, Samostatná práce); bez Marka Codex jen
  v mezích dohody, křížová kontrola Astrou bez dohody se odloží a ohlásí. `codex/AGENTS.md`: `codex exec`/`claude -p`
  s výslovným modelem, drahé jen podle dohody. `chatgpt/vlastni-pokyny.md` beze změny (ChatGPT chat agenty nespouští).
- Ověřeno testy (`tests/test-hooks.py`, dočasný HOME). **Neověřeno živě:** že Claude Code ukáže `systemMessage` u
  `PreToolUse` s `allow` (pole je podle vestavěné dokumentace Claude Code 2.1.337 „Display a message to the user (all
  hooks)“) a jak se chová `deny` u `Workflow`.
- Na každém stroji je třeba založit `agenti.json` (Marek), jinak platí jen volné modely.
- `$(mktemp)` a `$(mktemp -d)` bez šablony a bez `-p` se berou jako cesta v `/tmp`, takže úklid `T=$(mktemp -d); …; rm -rf $T` okno neotevírá.

### 0.17.4

- **Požadavky na výsledek si agent nedomýšlí** (rozhodnutí Marka 30. 11. 2026). Do sekce „Nevymýšlej si“ v `pravidla.txt`
  přibyl bod: co má výrobek, systém nebo dokument umět a co Marek potřebuje nebo nepotřebuje, určuje Marek; co zadání
  neříká a mění řešení, rozsah nebo cenu, je otázka pro Marka, ne předpoklad. V „Samostatné práci“ bod (c) nově zahrnuje
  požadavky, které zadání neuvádí, a výslovně říká, že požadavek není technická věc. Důvod: 30. 11. 2026 session při návrhu
  HW kontroléru ADAHRS vyřadila ESP32 s tvrzením „rádio v primárním přístroji nepotřebujeme“; Marek to neřekl a rádio pro
  monitoring a konfiguraci chce. Stávající pravidlo mířilo jen na tvrzení o skutečném stavu (soubor, příkaz, verze).
- Totéž v `codex/AGENTS.md` a `chatgpt/vlastni-pokyny.md`. Hooky pravidlo nevynucují (Stop hook nepozná domněnku od faktu).
- Marek: nový text vlastních pokynů vložit do ChatGPT ručně; profil claude.ai (Instrukce pro Claude) upravit stejně.

### 0.17.3

- **Nabídka Workflow** (rozhodnutí Marka 27. 11. 2026). Nová sekce `pravidla.txt` „Workflow (víc agentů naráz)“: má-li práce
  4 a víc stejných kusů s nezávislým ověřením každého, nebo jde-li o kontrolu velké změny po oblastech s vyvrácením nálezů,
  session nabídne Markovi Workflow jednou větou (co, kolik agentů, model Sonnet nebo Opus, proč) a spustí ho až po „ano“.
  Nenabízí se u práce na pár kroků, u postupu krok za krokem ani tam, kde stačí test. Nezávislá kontrola jiným modelem
  zůstává Codex. Důvod: při úklidu báze 23. 11. 2026 (20 poznámek, příprava → kontrola → oprava → zápis) se Workflow hodil
  a session ho nenabídla.
- Jen Claude Code: Codex ani ChatGPT nástroj Workflow nemají, `codex/AGENTS.md` a `chatgpt/vlastni-pokyny.md` beze změny.
  Hooky pravidlo nevynucují.

### 0.17.2

- **Deník do projektu, poučení do báze** (rozhodnutí Marka 23. 11. 2026). Měření báze ukázalo 47 poznámek přepsaných víc než
  10× (nejvíc 63×), které sloužily jako deník nebo dokumentace projektu. Příčina: hranice v pravidlech chyběla a `pravidla.txt`
  s bází jako dokumentací projektu přímo počítal („ani když je báze dokumentací projektu“).
- Nová sekce `pravidla.txt` „Deník do projektu, poučení do báze“: rozhoduje, kdo to bude číst. Deník práce (stav, plán, otevřené
  body, průběh, měření z jednotlivých dnů, zadání) patří do projektu (`HANDOFF.md`, README, dokumentace v gitu); do báze jen to,
  co potřebuje někdo jiný a co platí i po skončení práce (poučení, rozhodnutí s důvody, postupy, popis systému) a rozcestník
  projektu. Výjimka na Markův pokyn: krátký seznam otevřených bodů v bázi. Totéž zkráceně v `codex/AGENTS.md`,
  `chatgpt/vlastni-pokyny.md` a v připomínce `baze-start.sh`.
- Pravidlo hooky nevynucují. Odmítnutí nové poznámky s datem v názvu souboru na serveru báze je zadané session edge (23. 11. 2026, při vydání 0.17.2 nenasazeno).
- Marek: po změně `chatgpt/vlastni-pokyny.md` vložit nový text do ChatGPT ručně; profil claude.ai doplnit o novou sekci.

### 0.17.1

- **Oprava: hook zamítal každého subagenta.** `pretool-guard.py` od 0.12.0 vyžadoval u nástroje `Agent` parametr
  `run_in_background: true`. Claude Code ale parametr z nástroje někdy odebírá (režim „fork“: schéma ho nemá, agent běží vždy
  na pozadí) a hodnotu poslanou modelem zahodí dřív, než ji hook uvidí. Zjištěno 23. 11. 2026 v session na Fable 5.2
  (Claude Code 2.1.329): čtyři volání `Agent` zamítnuta, dvě z nich měla v přepisu `run_in_background: "true"`. O režimu rozhoduje
  brána v Claude Code (`CLAUDE_CODE_FORK_SUBAGENT`, příznak na straně Anthropic), ne verze; hook ji nevidí.
- **Nové pravidlo:** smlouva (`HOTOVO:`, `PŘI CHYBĚ:`) se vyžaduje dál; `run_in_background: false` = `deny`; chybějící parametr
  hook doplní na `true` přes `updatedInput` a volání povolí. `dohled.py` pozná agenta na pozadí podle výsledku spuštění
  (`async_launched`), ne podle parametru, jinak by Stop hook delegace v režimu bez parametru nehlídal.
- **Ověřeno živě** (23. 11. 2026, Claude Code 2.1.330, `claude -p` ve zkušebním projektu s hookem z repa): Fable 5.2 i Opus 5.5
  bez parametru → hook vrátil `allow` + `updatedInput`, výsledek „Async agent launched successfully“, žádná chyba kvůli klíči navíc.
  **Neověřeno:** že `updatedInput` vynutí pozadí tam, kde by agent bez parametru běžel v popředí. Kontrolní běh Opus 5.5 bez
  hooku spustil agenta na pozadí taky, režim s výchozím popředím (19. 11. 2026) se 23. 11. nepodařilo navodit.
- **Slepá ulička:** poznat z přepisu, co model poslal, nejde. Volání nástroje se do přepisu zapíše až po hooku `PreToolUse`
  (ověřeno značkou v příkazu: 0 výskytů v přepisu ve chvíli běhu nástroje).

### 0.17.0

- Nativní plugin Codexu (`.codex-plugin/plugin.json`, `hooks/codex-hooks.json`), aktualizace z GitHubu sama.
- `hooks/codex-start.py` a `tests/test-codex-start.py` odebrány, Claude plugin do `~/.codex` nesahá; nový `hooks/codex-uklid.py`.
- Pravidla Codexu vkládá `pravidla-start.sh` (od 0.22.0 je zapisuje do `~/.codex/AGENTS.md`); `baze-start.sh` v Codexu bez úvodní `[`.

Před nasazením projdi stávající testy v `tests/` a `python3 tests/test-codex-parita.py`.
Pro izolované živé ověření důvěry použij `codex exec --dangerously-bypass-hook-trust … < /dev/null`
nad předem zkontrolovanými testovacími hooky. Běžná relace používá schválení přes
`/hooks`. Pro brzdu zápisu, dohled a kontrolu dokončení musí mít relace přepis. V Codexu 0.171.0 výstup `exec --json` nezahrnuje zprávy o běhu hooků.

### 0.16.1

- Sdílený strážce používá stejné kontroly vstupního přesměrování a symbolických odkazů u obou klientů.
- Aktualizace Codexu zálohuje jen původní uživatelskou konfiguraci podle pravidel výše.
- Při zamítnutí Codex uvede jednou větou co a proč a přidá přesný příkaz pro Marka nebo popis ruční úpravy.
  Ručně zadaný `!příkaz` v TUI podléhá platným oprávněním. [Klávesové zkratky CLI](https://learn.chatgpt.com/docs/cli/reference#interactive-shortcuts)
- Místní přepisy obsahují `collaboration.spawn_agent` s polem `message`. U nativního
  `spawn_agent` strážce ověřuje smlouvu také ve strukturovaném vstupu `items`, který podporuje
  Codex v1. [Schéma nástroje](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/tools/handlers/multi_agents_spec.rs#L571-L580)
- Pole `agent_id` ve vstupu `PreToolUse` pro nativního subagenta potvrzuje zdroj Codexu 0.171.0.
  Prohlédnuté přepisy neobsahovaly vstup tohoto hooku od subagenta. [Zdroj Codexu](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/hook_runtime.rs#L207-L210), [jen u subagenta](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/hook_runtime.rs#L1088-L1106)
