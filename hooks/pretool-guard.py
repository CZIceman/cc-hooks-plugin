#!/usr/bin/env python3
"""PreToolUse hook (marek-cc-hooks) — plugin je jediný strážce: rizikové ptá, ostatní výslovně povolí.

Rozhodnutí Marka 18. 11. 2026 (0.11.0): „vyřešit systémově a jednou provždy“. Agenti, kteří běží bez člověka
(v noci), se zastavovali na zbytečných oknech: za 3 týdny 65 oken, skoro všechna zbytečná (pracovní adresář agenta
v kontejneru, dočasné složky, soubor v gitu). Navíc vedle oken hooku vyskakovala běžná okna Claude Code.

Princip: souhlas nehlídá model, ale okno oprávnění Claude Code. Rizikovou akci hook vrátí jako
permissionDecision "ask" (Marek potvrdí). Co rizikové není, hook od 0.11.0 VÝSLOVNĚ POVOLÍ ("allow"),
takže se neukáže ani běžné okno Claude Code. Výjimka: interaktivní nástroje (AskUserQuestion, ExitPlanMode,
EnterPlanMode) hook nechává bez výstupu, ať allow neobejde dialog s uživatelem. Vypínač: MAREK_HOOK_ALLOW=off
(pak se allow nevypisuje, chování jako do 0.10.0). Chyba skriptu = exit 0 bez výstupu (bez allow).

Okno (ask) jen na:
  (a) NEVRATNOU ZTRÁTU DAT: mazání/přepis cesty, která leží v datovém úložišti A NEJDE VRÁTIT.
      Vratné: dočasné složky (/tmp, /var/tmp, /dev/shm, /run/user/N kromě gvfs a doc), ~/.cache, scratchpad,
      ~/.claude/jobs/*/tmp, paměť Claude, adresář projektu, __pycache__ a *.pyc, lokálně i čistý sledovaný soubor
      v git pracovní kopii. Datová úložiště lokálně: domov, /home, /root, /mnt, /media, /run/media, /srv, gvfs;
      vzdáleně (ssh, pct exec): /mnt, /media, /home, /srv/dev-disk-*, /export, /var/lib/vz, /var/lib/pve, /etc/pve,
      /config; vzdáleně je navíc vratný log (*.log, *.log.N) a cesta se segmentem „claude“.
      Mimo datová úložiště (lokálně /opt, /etc, vzdáleně /srv/cfd, /root…) se mazání neptá.
      Dále destruktivní git (mimo scratchpad a /tmp) a operace s disky, které ničí data;
  (b) čtení obsahu tajných souborů (klíče, historie, tokeny), Bash i nástroj Read;
  (c) změnu nastavení a hooků Claude Code (~/.claude/settings*, hooks, plugins, ~/.config/marek-hooks,
      /etc/claude-code) a klíčů (.ssh, .gnupg); výjimka: ~/.ssh/known_hosts* je veřejný soubor.
Systémové změny (sudo, dnf, systemctl, zápis do /etc) a push se neptají. Běhy agentů se také nikdy neptají, ale od 0.18.0
o jejich spuštění rozhoduje dohoda o agentech (níže).
Od 0.10.0 navíc brzda zápisu do báze: `zapis` v tahu, kde se pracovalo, se poprvé zamítne (nejdřív výsledek
Markovi, pak zápis; rozhodnutí Marka 14. 11. 2026). Podrobnosti u kódu brzdy.
Zahazování otázek AskUserQuestion podle textu (0.7.0) je zrušené: kdy se ptát, určují pravidla.
Od 0.12.0 navíc dohled nad delegací: Agent musí běžet na pozadí a mít smlouvu (HOTOVO:, PŘI CHYBĚ:), dlouhá zpráva
jiné session (SendMessage nad 300 znaků) také; jinak deny. Vypínač MAREK_DOHLED=off. Viz blok „dohled“ u kódu.
Od 0.18.0 dohoda o agentech (rozhodnutí Marka 6. 12. 2026, bez vypínače, nikdy okno): každé spuštění agenta (Agent/Task,
Workflow, `claude -p`, `claude --bg`, `codex exec`/`review` v Bash) musí mít model výslovně, jinak deny. Od 0.29.0 žádný
model není volný (dřív Haiku, Sonnet a další): Claude, GPT i Gemini jen podle dohody v ~/.config/marek-hooks/agenti.json (mění ji jen Marek, zápis je v PROTECT), jinak deny.
Viz blok „dohoda o agentech“ u kódu.

Od 0.19.0 obsluha (rozhodnutí Marka 10. 12. 2026): okno jen když je Marek u práce. Je-li jeho poslední zpráva v přepisu
session starší než 10 minut (MAREK_OBSLUHA_MIN; „off“ = vždy okno), hook místo okna akci zamítne (deny) s důvodem a radou,
takže práce bez obsluhy nestojí. Přepis `cp`/`mv` s -n (jen s jednoduchými volbami) okno nedělá vůbec.
Viz blok „obsluha“ u kódu.

Hodnotí se jen to, co shell skutečně spustí: příkaz se rozloží na jednoduché příkazy, těla heredoců
se přeskočí, řetězce zůstanou jedním slovem (slovo „rm“ v echo/grep nebo v kódu Pythonu nevadí),
`sudo`, `timeout`, `env`, `bash -c '…'` se rozbalí, jednoduchá přiřazení (S=…; rm $S/x) se dosadí.
Příkazy uvnitř `ssh host …` a `pct exec N -- …` běží jinde (vzdálená pravidla, sleduje se `cd` od „/“).
Kód skriptů (python3 -c, heredoc) se nehodnotí. Dohodu o agentech změněnou skriptem pozná otisk (POTVRZENO).
Kontrola dokumentace při `git push` (0.29.0) je háček gitu, viz hooks/dokumentace.py; tady se jen hlídá, že se neobchází.
"""
import glob, json, os, re, shlex, subprocess, sys, time

# Chyba skriptu = akce pokračuje (exit 0 bez výstupu, bez allow).
sys.excepthook = lambda *a: os._exit(0)


# Codex: PreToolUse riziko zamítne, u bezpečné akce mlčí. PermissionRequest
# se volá až při žádosti Codexu o povolení a schvaluje jen nerizikový Bash.
CODEX = os.environ.get("MAREK_HOOK_KLIENT") == "codex"
AGY = os.environ.get("MAREK_HOOK_KLIENT") == "antigravity"  # od 0.24.0 přes hooks/agy-guard.py
CODEX_ASK = ("Rizikovou akci Codex zastavil. Jednou větou Markovi popiš, co se zastavilo a proč. "
             "U shellové akce připoj jeden přesný příkaz, který Marek spustí sám v terminálu "
             "nebo v Codex TUI jako `!příkaz` podle platných oprávnění. "
             "U úpravy souboru uveď přesně, co a kde má změnit. Citlivé údaje nevypisuj. "
             "Pojistku neobcházej. Důvod: ")


UPDATED = None  # upravený vstup nástroje (updatedInput), který hook vrátí spolu s povolením
SYSMSG = None  # řádek pro Marka (vrchní pole systemMessage), např. spuštění agenta podle dohody


def out(decision, reason):
    if CODEX:
        if EVENT == "PermissionRequest":
            if decision == "allow":
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                      "decision": {"behavior": "allow"}}}, ensure_ascii=False))
            sys.exit(0)  # ask/deny: mlčet = okno Codexu
        if decision == "allow":
            sys.exit(0)  # PreToolUse v Codexu allow nepodporuje
        reason = (CODEX_ASK + reason) if decision == "ask" else reason
        decision = "deny"
    elif decision == "ask":
        pryc = bez_obsluhy()
        if pryc:
            decision, reason = "deny", OBSLUHA_DENY.format(lim=pryc[0], pozn=pryc[1], duvod=reason)
    o = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
    if UPDATED is not None and decision != "deny":
        o["updatedInput"] = UPDATED
    r = {"hookSpecificOutput": o}
    if SYSMSG and decision != "deny":
        r["systemMessage"] = SYSMSG
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0)


# Interaktivní nástroje: allow by mohlo obejít dialog s uživatelem, hook u nich mlčí.
INTERACTIVE = ("AskUserQuestion", "ExitPlanMode", "EnterPlanMode")
HOOK_ALLOW = os.environ.get("MAREK_HOOK_ALLOW", "on") != "off"


def finish():
    """Nic rizikového nenalezeno: výslovné povolení (plugin je jediný strážce), jinak mlčení."""
    if HOOK_ALLOW and tool not in INTERACTIVE:
        out("allow", "marek-cc-hooks: bez rizika")
    if UPDATED is not None or (SYSMSG and not CODEX):
        r = {"hookSpecificOutput": {"hookEventName": "PreToolUse", **({"updatedInput": UPDATED} if UPDATED is not None else {})}}
        if SYSMSG:
            r["systemMessage"] = SYSMSG
        print(json.dumps(r, ensure_ascii=False))
    sys.exit(0)


try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if not isinstance(d, dict):
    sys.exit(0)

tool = d.get("tool_name", "")
EVENT = d.get("hook_event_name") or "PreToolUse"
if CODEX and EVENT == "PermissionRequest" and tool != "Bash":
    sys.exit(0)
ti = d.get("tool_input") or {}
if EVENT == "PostToolUse" and not CODEX:
    # Zápis dohody nástrojem Edit nebo Write prošel oknem (PROTECT), její znění je tím potvrzené (0.29.0, viz POTVRZENO).
    _h = os.path.expanduser("~")
    if tool in ("Edit", "Write") and os.path.realpath(os.path.expanduser(str(ti.get("file_path") or ""))) \
            == os.path.realpath(_h + "/.config/marek-hooks/agenti.json"):
        import hashlib
        with open(_h + "/.config/marek-hooks/agenti.json", "rb") as _f:
            _otisk = hashlib.sha256(_f.read()).hexdigest()
        os.makedirs(_h + "/.local/state/marek-hooks", mode=0o700, exist_ok=True)
        with open(_h + "/.local/state/marek-hooks/agenti-potvrzeno.sha256", "w", encoding="utf-8") as _f:
            _f.write(_otisk)
    sys.exit(0)
sid = d.get("session_id", "x")
scratch = d.get("scratchpad_dir") or ""
home = os.path.realpath(os.path.expanduser("~"))
if CODEX:
    import codex_transcript
    import fcntl
    import stat
if CODEX or AGY:
    codex_home = os.path.realpath(os.path.expanduser(os.environ.get("CODEX_HOME") or home + "/.codex"))


# Adresáře projektu = CLAUDE_PROJECT_DIR (kde session začala) a aktuální cwd (mění se po `cd`);
# domovský adresář a "/" za projekt nepovažujeme.
cwd = d.get("cwd") or ""
projs = []
for _p in (os.environ.get("CLAUDE_PROJECT_DIR") or "", cwd):
    _rc = os.path.realpath(_p) if _p else ""
    if _rc and _rc not in ("/", home) and _rc not in projs:
        projs.append(_rc)

# ---------- obsluha (0.19.0): okno jen když je Marek u práce ----------
# Rozhodnutí Marka 10. 12. 2026 („chci, aby to pracovalo automaticky na pozadí“; „automaticky podle 10 minut“):
# okno, na které nemá kdo odpovědět, zastaví práci na hodiny (10. 12. čekal `cp` přes ssh 5 h 7 min, dřív i 16,8 h).
# Je-li poslední Markova zpráva v přepisu session starší než hranice, hook místo okna (ask) akci zamítne (deny)
# s důvodem a radou; agent pokračuje vratnou cestou nebo krok odloží do hlášení. Pojistky tím nepadají.
# Markova zpráva = řádek přepisu type „user“ s origin.kind „human“ (ověřeno na Claude Code 2.1.337; budíky, zprávy
# jiných agentů, oznámení úloh ani výsledky nástrojů ho nemají). Markův klik v okně (permissionDecision.source
# „user_temporary“) se nepočítá: přehrání ukázalo, že Marek často odklepne okno a odejde (16,8 h čekání 15. 11.). Časy řádků v přepisu nejsou seřazené (po zhuštění
# se vracejí i o hodiny), proto se nehledá „první starý řádek“, ale jakákoli Markova zpráva mladší než hranice
# v celém přepisu.
# Bez přepisu (transcript_path chybí, nejde číst) nelze rozhodnout: okno jako dřív. Přepis bez Markovy zprávy
# (subagent s vlastním přepisem, `claude -p`) = bez obsluhy.
# Hranice v minutách: MAREK_OBSLUHA_MIN (výchozí OBSLUHA_VYCHOZI); „off“ = vždy okno.
# Režim „odcházím“ (rozhodnutí Marka 10. 12. 2026; přehrání ukázalo, že 8 z 12 dlouhých čekání začalo do 10 minut po
# Markově zprávě, po které odešel): když Marek ohlásí odchod, agent spustí v Bash samotný příkaz `marek-bez-obsluhy`.
# Hook si zapíše čas do OBSLUHA_STAV (tmpfs) a příkaz nahradí hlášením. Od té chvíle se počítá jen Markova zpráva
# novější než zápis: okna se zamítají hned, bez čekání na hranici. Další Markova zpráva režim zruší.
OBSLUHA_PRIKAZ = "marek-bez-obsluhy"
OBSLUHA_VYCHOZI = 10
OBSLUHA_CAS = 5  # s; čtení přepisu 359 MB trvá asi 1 s (10. 12. 2026), delší = okno jako dřív
OBSLUHA_DENY = ("Marek není u práce (ohlásil odchod, nebo je jeho poslední zpráva v session starší než {lim:g} min{pozn}), "
                "okno oprávnění by čekalo bez obsluhy, proto zamítnuto. {duvod} Udělej to vratně (`cp -n` / `mv -n` místo přepisu, "
                "`--backup=numbered`, jiné jméno souboru, cíl v /tmp nebo v projektu) nebo krok odlož a uveď ho "
                "v hlášení. Pojistku neobcházej. Po Markově další zprávě se u téže akce zase otevře okno.")
_HUMAN = re.compile(rb'"kind"\s*:\s*"human"')


def _obsluha_min():
    """(hranice v minutách nebo None = vypnuto, poznámka k neplatné hodnotě)."""
    v = os.environ.get("MAREK_OBSLUHA_MIN", "").strip().lower()
    if v == "off":
        return None, ""
    if not v:
        return float(OBSLUHA_VYCHOZI), ""
    try:
        n = float(v.replace(",", "."))
        if 0 < n < float("inf"):
            return n, ""
    except ValueError:
        pass
    return float(OBSLUHA_VYCHOZI), f"; MAREK_OBSLUHA_MIN={v!r} je neplatné, platí {OBSLUHA_VYCHOZI}"


def _obsluha_stav():
    """Soubor s časem ohlášeného odchodu pro tuto session (jméno z otisku celého ID); bez ID None."""
    sid_ = d.get("session_id")
    if not isinstance(sid_, str) or not sid_:
        return None
    import hashlib
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", f"marek-hooks-{os.getuid()}",
                        "bez-obsluhy-" + hashlib.sha256(sid_.encode()).hexdigest()[:32])


def bez_obsluhy():
    """(hranice, poznámka), když Marek u práce není; None, když je, když je hlídání vypnuté nebo to nelze určit."""
    try:
        lim, pozn = _obsluha_min()
        if lim is None:
            return None
        from datetime import datetime
        mez = time.time() - lim * 60
        odchod = float("-inf")
        try:
            odchod = float(open(_obsluha_stav() or "", encoding="utf-8").read().strip())  # ohlášený odchod
        except (OSError, ValueError):
            pass
        konec = time.monotonic() + OBSLUHA_CAS
        with open(d.get("transcript_path") or "", "rb") as fh:
            for i, ln in enumerate(fh):  # celý přepis po řádcích: časy nejsou seřazené, řádek se skládá jen jednou
                if not i % 4096 and time.monotonic() > konec:
                    return None  # nestihne se (limit hooku 10 s): okno jako dřív
                if b'"human"' not in ln or not _HUMAN.search(ln):
                    continue
                try:
                    r = json.loads(ln)
                    o = r.get("origin")
                    if (r.get("type") == "user" and not r.get("isSidechain") and isinstance(o, dict)
                            and o.get("kind") == "human"):
                        cas = datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()
                        if cas >= mez and cas > odchod:
                            return None
                except Exception:
                    continue
        return lim, pozn
    except Exception:
        return None


# ---------- brána a brzda báze ----------
BRAIN_FREE = {"ToolSearch", "AskUserQuestion", "ReadNotifications"}
CODEX_BRAIN_FREE = {"tool_search", "request_user_input", "list_mcp_resources",
                   "list_mcp_resource_templates", "mcp_resource_search"}


def brain_tool(name):
    return bool(codex_transcript.brain_method(name)) if CODEX else "Second_Brain" in name


def asked_to_write(prompt):
    return bool(re.search(r"zapi[sš]|zapsat|do b[aá]ze|v[yý]tah", prompt, re.I))


def claude_work():
    turn_id, worked, asked = "", False, False
    with open(d.get("transcript_path") or "", encoding="utf-8") as transcript:
        for n, line in enumerate(transcript):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            m = r.get("message")
            if not isinstance(m, dict):
                continue
            c = m.get("content")
            if r.get("type") == "user":
                txt = c if isinstance(c, str) else " ".join(
                    b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"
                ) if isinstance(c, list) else ""
                if txt or (isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "image" for b in c)):
                    turn_id, worked, asked = str(r.get("uuid") or n), False, asked_to_write(txt)
            elif r.get("type") == "assistant" and isinstance(c, list):
                worked |= any(isinstance(b, dict) and b.get("type") == "tool_use"
                              and not brain_tool(b.get("name", "")) and b.get("name") not in BRAIN_FREE for b in c)
    return turn_id, worked, asked


def codex_work():
    turn_id = d.get("turn_id")
    current = codex_transcript.turn(d.get("transcript_path") or "", turn_id)
    if current is None:
        return turn_id, False, False
    prompt, tools = current
    worked = any(not brain_tool(b["name"]) and b["name"] not in CODEX_BRAIN_FREE for b in tools)
    return turn_id, worked, asked_to_write(prompt)


def read_state(path, default=""):
    try:
        with open(path, encoding="utf-8") as stream:
            return stream.read()
    except FileNotFoundError:
        return default


def write_state(path, value):
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(value)


def check_brain(path, rules_called, write_call, free):
    if rules_called:
        write_state(path, "ok")
    elif CODEX and not free and not os.path.exists(path):
        # Brána jen pro Codex (modely GPT). Claude ji od 0.20.0 nemá: pokyn hledat v bázi dává SessionStart
        # i s důvodem a zamítnutí jen přidávalo kolo navíc (článek Anthropicu „Unhobbling agent harnesses“, 8. 12. 2026).
        count_path = path + ".n"
        n = int(read_state(count_path, "0"))
        if n < 2:
            write_state(count_path, str(n + 1))
            out("deny", "Pravidlo báze: než začneš cokoli řešit, zavolej `pravidla` (a `hledej`). "
                "Použij nástroje MCP serveru second-brain.")
    if write_call and os.environ.get("MAREK_ZAPIS_BRZDA", "on") != "off":
        try:
            turn_id, worked, asked = codex_work() if CODEX else claude_work()
        except Exception:
            return  # nedostupný přepis: stávající výjimka
        write_path = path.removesuffix(".baze") + ".zapis"
        if worked and not asked and read_state(write_path, None) != turn_id:
            write_state(write_path, turn_id)
            out("deny", "Pravidlo: nejdřív výsledek předlož Markovi, do báze zapiš až po jeho reakci, jednou za téma. "
                "V tomto tahu se pracovalo, zápis proto odlož a na konec hlášení napiš jedním řádkem, co a kam zapíšeš. "
                "Výjimka: session běží bez Marka (naplánovaná úloha, práce pro řídící session); pak volání zopakuj, projde.")


if not d.get("agent_id") and EVENT in ("PreToolUse", "PostToolUse"):
    st = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp",
                      f"marek-hooks-codex-{os.getuid()}" if CODEX else "marek-hooks")
    safe_sid = re.sub(r"[^A-Za-z0-9_-]", "", sid)
    if CODEX and safe_sid and d.get("session_id"):
        method = codex_transcript.brain_method(tool)
        # Bránu otevře úspěšné volání pravidel, ne samotný pokus.
        response = d.get("tool_response")
        rules_called = (EVENT == "PostToolUse" and method == "pravidla" and isinstance(response, dict)
                        and ("content" in response or "structuredContent" in response) and not response.get("isError"))
        free = bool(method) or tool in CODEX_BRAIN_FREE
        if rules_called or EVENT == "PreToolUse" and (not free or method == "zapis"):
            try:
                os.makedirs(st, mode=0o700, exist_ok=True)
                directory = os.lstat(st)
                if stat.S_ISDIR(directory.st_mode) and directory.st_uid == os.getuid() and not directory.st_mode & 0o077:
                    path = os.path.join(st, safe_sid + ".baze")
                    fd = os.open(path + ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
                    with os.fdopen(fd, "rb") as lock:
                        fcntl.flock(lock, fcntl.LOCK_EX)
                        check_brain(path, rules_called, method == "zapis", free)
            except (OSError, ValueError):
                pass  # Chyba stavu báze nevyřadí strážce souborů a příkazů Codexu.
    elif not CODEX:
        os.makedirs(st, exist_ok=True)
        check_brain(os.path.join(st, safe_sid + ".baze"), "Second_Brain__pravidla" in tool,
                    "Second_Brain__zapis" in tool, tool in BRAIN_FREE or brain_tool(tool))
if EVENT == "PostToolUse":
    sys.exit(0)

# ---------- dohled nad delegovanou prací (0.12.0): zadání musí mít smlouvu ----------
# Agent: prompt s „HOTOVO:“ i „PŘI CHYBĚ:“ a běh na pozadí (jakýkoli subagent_type): výslovné false = deny, chybějící
# parametr doplní hook na true (updatedInput). Agent v popředí
# drží tah šéfa a budík (CronCreate) se spouští jen při nečinnosti, zaseknutého by nikdo nehlídal (Marek 19. 11.).
# SendMessage nad 300 znaků musí mít oba štítky, kromě zpráv začínajících [ACK] / STAV: / ODPOVĚĎ: a zpráv „main“.
# Vypínač: MAREK_DOHLED=off.
if os.environ.get("MAREK_DOHLED", "on").strip().lower() != "off":
    if CODEX and tool == "spawn_agent":
        prompt = ti.get("message") or ti.get("prompt") or ""
        if not prompt and isinstance(ti.get("items"), list):
            prompt = "\n".join(item["text"] for item in ti["items"] if isinstance(item, dict)
                               and item.get("type") == "text" and isinstance(item.get("text"), str))
        if "HOTOVO:" not in prompt or "PŘI CHYBĚ:" not in prompt:
            out("deny", "Subagent musí dostat zadání se štítky HOTOVO: (podle čeho pozná hotovo) a PŘI CHYBĚ: (co smí udělat sám).")
    elif not CODEX and tool == "Agent":
        _bg = ti.get("run_in_background")
        if _bg is None:
            # Od 0.17.1: chybějící parametr doplní hook sám. Claude Code ho u některých modelů z nástroje odebírá
            # a agenta pouští vždy na pozadí (Fable 5.2, 2.1.329, 23. 11. 2026); hook ho pak nevidí, ani když ho
            # model pošle, a dřívější „deny bez parametru“ zamítlo každého agenta. Kde parametr existuje, platí true.
            UPDATED = {**ti, "run_in_background": True}
        elif not (_bg is True or (isinstance(_bg, str) and _bg.strip().lower() == "true")):
            out("deny", "Subagent musí běžet na pozadí (run_in_background vynech nebo dej true). Agent v popředí blokuje "
                "tah a během něj se nespustí žádný budík, takže by ho nikdo nehlídal.")
    elif not CODEX and tool == "SendMessage":
        _m = ti.get("message")
        _to = str(ti.get("to", ""))
        # Od 0.20.0 štítky jen u zadání jiné session; vlastní subagent (ID a + 16 hex) je nepotřebuje.
        if isinstance(_m, str) and len(_m) > 300 and _to.lower() != "main" \
                and ti.get("recipient_kind") != "agent" and not re.fullmatch(r"a[0-9a-f]{16}", _to) \
                and not _m.lstrip().startswith(("[ACK]", "STAV:", "ODPOVĚĎ:")) \
                and not ("HOTOVO:" in _m and "PŘI CHYBĚ:" in _m):
            out("deny", "Zadání jiné session bez štítků HOTOVO: a PŘI CHYBĚ: (z nich dohled vede knihu otevřených zadání) "
                "– doplň je, nebo pokud jde o hlášení či odpověď, začni zprávu STAV: nebo ODPOVĚĎ:.")

# ---------- dohoda o agentech (0.18.0, rozhodnutí Marka 6. 12. 2026): bez vypínače, nikdy okno ----------
# 6. 12. 2026 session pustila osm subagentů bez parametru model; zdědili model session (Fable) a za čtvrt hodiny
# vyčerpali pětihodinový limit a asi čtvrtinu týdenního. Okno by zastavilo práci na pozadí (v noci), proto o drahém
# modelu rozhoduje dohoda, kterou Marek potvrdil předem (soubor DOHODA, zápis do něj je v PROTECT = okno).
# Jedna funkce pro všechny cesty: Agent/Task (fork = model „fork“), Workflow a `claude -p` /
# `codex exec`/`review` v Bash (viz check). Selhání posouzení zavírá (deny), ne pouští. Smlouva a pozadí (blok výše) mají přednost; počítá se až těsně před povolením.
VOLNE = []  # volné rodiny, když soubor nebo klíč „volne“ chybí; od 0.29.0 žádné (Marek 31. 12. 2026: „bez výjimky“)
DOHODA = home + "/.config/marek-hooks/agenti.json"
POCTY = home + "/.local/state/marek-hooks/agenti-pocty.json"  # kolikrát se podle které dohody spouštělo (podle id)
POTVRZENO = home + "/.local/state/marek-hooks/agenti-potvrzeno.sha256"  # otisk dohody, kterou Marek potvrdil v okně
BEZ_MODELU = ("Uveď model výslovně; bez něj agent dědí model session nebo výchozí model. "
              "Model a počet agentů určuje dohoda s Markem.")


def _rodina(model, rodiny):
    """Rodina = podřetězec názvu modelu bez ohledu na velikost písmen („opus“ sedí na claude-opus-5-5)."""
    return any(r.lower() in model.lower() for r in rodiny)


def _otisk_dohody():
    try:
        with open(DOHODA, "rb") as stream:
            return __import__("hashlib").sha256(stream.read()).hexdigest()
    except OSError:
        return ""


def _nacti_dohodu():
    """(volné rodiny, dohody, chyba). Chybějící soubor = žádná dohoda, bez chyby."""
    try:
        with open(DOHODA, encoding="utf-8") as stream:
            data = json.load(stream)
        seznam = lambda x: isinstance(x, list) and all(isinstance(i, str) and i.strip() for i in x)
        if not isinstance(data, dict) or not seznam(data.get("volne", VOLNE)) or not isinstance(data.get("dohody", []), list):
            raise ValueError("čekám objekt s klíči volne (seznam rodin) a dohody (seznam)")
        for x in data.get("dohody", []):
            if not (isinstance(x, dict) and isinstance(x.get("id"), str) and x["id"].strip() and seznam(x.get("modely", []))
                    and all(isinstance(x.get(k, ""), str) for k in ("projekt", "ucel", "plati_do"))
                    and (x.get("nejvys") is None or (type(x["nejvys"]) is int and x["nejvys"] >= 0))
                    and isinstance(x.get("workflow", False), bool)):
                raise ValueError(f"neplatný záznam dohody {json.dumps(x, ensure_ascii=False)[:80]}")
            if x.get("plati_do"):
                __import__("datetime").date.fromisoformat(x["plati_do"])
        return data.get("volne", VOLNE), data.get("dohody", []), None
    except FileNotFoundError:
        return VOLNE, [], None
    except Exception as e:  # i nečekaná chyba (např. RecursionError u hluboce vnořeného JSON) = neplatný soubor
        return VOLNE, [], f"soubor dohody {DOHODA} je nečitelný nebo neplatný ({type(e).__name__}: {str(e)[:80]})"


def dohoda_agentu(spusteni):
    """spusteni: [(model, workflow)]. Neuvedený model nebo drahý model mimo dohodu = deny (nikdy ask). Drahý model
    podle dohody přičte pod zámkem (souběžná volání Agent v jedné zprávě) a vrátí řádky pro Marka (systemMessage)."""
    if any(not wf and not m for m, wf in spusteni):
        out("deny", BEZ_MODELU)
    volne, dohody, chyba = _nacti_dohodu()
    drahe = [(m, wf) for m, wf in spusteni if wf or not _rodina(m, volne)]
    if not drahe:
        return None
    co = lambda m, wf: "Workflow" if wf else f"Model {m}"
    if chyba:
        out("deny", f"{co(*drahe[0])} nejde spustit: {chyba}. Oprav ho s Markem; změnu potvrdí v okně.")
    import fcntl
    from datetime import date
    proj = os.path.realpath(cwd) if cwd else ""
    radky = []
    try:
        os.makedirs(os.path.dirname(POCTY), mode=0o700, exist_ok=True)
        with open(POCTY + ".lock", "a") as zamek:
            fcntl.flock(zamek, fcntl.LOCK_EX)
            pocty = json.loads(read_state(POCTY, "{}") or "{}")
            if not isinstance(pocty, dict):
                raise ValueError("čekám objekt {id: počet}")
            for m, wf in drahe:
                duvody, shoda = [], None
                for x in dohody:
                    base = os.path.realpath(os.path.expanduser(x["projekt"])) if x.get("projekt") else ""
                    n, nejvys = pocty.get(x["id"], 0), x.get("nejvys")
                    if base and not (proj == base or proj.startswith(base.rstrip("/") + "/")):
                        duvody.append(f"~{x['id']}: jiný projekt ({x['projekt']})")  # ~ = na konec výpisu
                    elif wf and not x.get("workflow"):
                        duvody.append(f"{x['id']}: bez workflow")
                    elif not wf and not _rodina(m, x.get("modely", [])):
                        duvody.append(f"{x['id']}: jiné modely")
                    elif x.get("plati_do") and date.today() > date.fromisoformat(x["plati_do"]):
                        duvody.append(f"{x['id']}: platila do {x['plati_do']}")
                    elif nejvys is not None and n >= nejvys:
                        duvody.append(f"{x['id']}: vyčerpáno {n} z {nejvys}")
                    else:
                        shoda = x
                        break
                if shoda is None:
                    out("deny", f"{co(m, wf)} není v dohodě o agentech pro tento projekt "
                        f"({'; '.join(sorted(duvody, key=lambda t: t[0] == '~')[:3]).replace('~', '') or 'žádná dohoda'}). "
                        "Nejdřív zkus náš model na Chytrolinu (opencode run, skill delegace). Když nestačí a Marek agenta nepovolil "
                        "už v zadání, zeptej se ho předem: kolik, jaký model, na co a proč. Jeho souhlas zapiš do "
                        "~/.config/marek-hooks/agenti.json; zápis potvrdí v okně."
                        + (f" Bez dohody smíš: {', '.join(volne)}." if volne else ""))
                n = pocty[shoda["id"]] = pocty.get(shoda["id"], 0) + 1
                kolik = f"{n}. z {shoda['nejvys']}" if shoda.get("nejvys") is not None else f"{n}. spuštění (bez limitu)"
                radky.append(f"Spuštěn {'Workflow' if wf else f'agent na modelu {m}'} podle dohody {shoda['id']} "
                             f"({shoda.get('ucel', '')}), {kolik}.")
            write_state(POCTY + ".tmp", json.dumps(pocty, ensure_ascii=False))
            os.replace(POCTY + ".tmp", POCTY)
            potvrzeno = read_state(POTVRZENO).strip()
            if not potvrzeno:
                write_state(POTVRZENO, _otisk_dohody())
    except Exception as e:  # i nečekaná chyba (např. počet není číslo): drahý model se bez počítání nespustí
        out("deny", f"{co(*drahe[0])}: počítadlo dohody {POCTY} nejde číst ani zapsat ({e}).")
    if potvrzeno and potvrzeno != _otisk_dohody():
        # 0.29.0: soubor někdo změnil jinak než přes okno (skript, editor); o spuštění rozhodne Marek tady
        out("ask", "Dohodu o agentech někdo změnil mimo potvrzovací okno. " + " ".join(radky) + " Pustit?")
    return "\n".join(radky)


# Task = starší název nástroje Agent (smlouvu výše hlídá jen Agent, model i Task); dílna (zrušená) i jako mcp__dilna__zadej_ukol.
try:
    if not CODEX and tool in ("Agent", "Task"):
        _m = ti.get("model").strip() if isinstance(ti.get("model"), str) else ""
        if str(ti.get("subagent_type") or "").strip().lower() == "fork":
            _m = "fork"  # fork běží vždy na modelu session, parametr model se u něj ignoruje
        SYSMSG = dohoda_agentu([(_m, False)])
    elif not CODEX and tool == "Workflow":
        SYSMSG = dohoda_agentu([("", True)])
    elif re.search(r"(D_lna|dilna)__zadej_ukol$", tool, re.I):  # dílna zrušená (0.26.0, Marek 13. 12. 2026)
        out("deny", "Dílna je zrušená (Marek 13. 12. 2026: „Dílna je za mě obsolet“). Práci udělej sám, nebo ji "
            "deleguj subagentovi, Codexu či Antigravity podle pravidel.")
except Exception as e:  # selhání posouzení zavírá: agent se bez posouzení nespustí
    out("deny", f"Spuštění agenta se nepodařilo posoudit ({type(e).__name__}); zkontroluj vstup nástroje.")

# ---------- místa ----------
def under(p, base):
    return bool(base) and (p == base or p.startswith(base.rstrip("/") + "/"))

# Nastavení a hooky Claude Code a klíče: každý zápis i mazání se ptá.
PROTECT = [r"^%s/\.claude/(settings[^/]*\.json|hooks|plugins)(/|$)" % re.escape(home),
           r"^%s/\.config/marek-hooks(/|$)" % re.escape(home),
           r"^%s/\.local/state/marek-hooks(/|$)" % re.escape(home),  # počítadlo dohody o agentech (0.18.0)
           r"^/etc/claude-code(/|$)", r"/\.ssh(/|$)", r"/\.gnupg(/|$)",
           # Antigravity (0.24.0): pravidla, hooky, pluginy a nastavení oprávnění agy
           r"^%s/\.gemini/((config/)?(AGENTS|GEMINI)\.md|config/(hooks\.json|rules|plugins|mcp_config\.json)|antigravity-cli/settings\.json)(/|$)"
           % re.escape(home),
           r"/\.agents/(hooks\.json|mcp_config\.json)$"]  # hooky a MCP projektu v agy (křížová kontrola 13. 12. 2026)
if CODEX or AGY:
    PROTECT.extend(r"^%s/(AGENTS(?:\.override)?\.md|auth\.json|config\.toml|hooks\.json|hooks|marek-hooks|plugins|rules)(/|$)"
                   % re.escape(root) for root in {codex_home, home + "/.codex"})
    PROTECT.append(r"/\.codex/(AGENTS(?:\.override)?\.md|config\.toml|hooks\.json|hooks|rules)(/|$)")
    PROTECT.append(r"^/etc/codex(/|$)")
# Paměť Claude Code (0.30.0, Marek 1. 1. 2027): načítá se do každého nového rozhovoru, proto každý zápis potvrdí Marek
# v okně a objem má strop. Mazání se neptá (reversible). Zápis příkazem se zamítne: v okně by nebylo vidět znění.
PAMET = re.compile(r"^(%s/\.claude/projects/[^/]+/memory)(/.*)?$" % re.escape(home))
PAMET_POZNAMEK, PAMET_TEXT, PAMET_CELEK, PAMET_SEZNAM = 10, 300, 700, 1000  # počet poznámek, znaky: text, i s hlavičkou, MEMORY.md
PAMET_PRIKAZ = "zápis do paměti Claude příkazem"

def pamet_zapis(p):
    """(rozhodnutí, důvod) pro Edit/Write do paměti."""
    slozka = PAMET.match(p).group(1)
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            stary = f.read()
    except OSError:
        stary = None
    if tool == "Write":
        novy = str(ti.get("content") or "")
    elif not ti.get("old_string"):  # prázdné old_string: Edit soubor založí nebo naplní celý
        novy = str(ti.get("new_string") or "")
    else:
        novy = (stary or "").replace(str(ti.get("old_string") or ""), str(ti.get("new_string") or ""),
                                     -1 if ti.get("replace_all") else 1)
    potiz = None
    if p == slozka + "/MEMORY.md":
        if len(novy) > PAMET_SEZNAM:
            potiz = f"seznam MEMORY.md by měl {len(novy)} znaků, strop je {PAMET_SEZNAM}"
    else:
        text = re.sub(r"\A---\n.*?\n---[ \t]*(\n|\Z)", "", novy, count=1, flags=re.S).strip()
        pocet = sum(len([x for x in fs if os.path.join(r, x) not in (p, slozka + "/MEMORY.md")])
                    for r, _, fs in os.walk(slozka)) + 1
        if len(text) > PAMET_TEXT or len(novy) > PAMET_CELEK:
            potiz = (f"poznámka by měla {len(text)} znaků textu a {len(novy)} i s hlavičkou, "
                     f"strop je {PAMET_TEXT} a {PAMET_CELEK}")
        elif stary is None and pocet > PAMET_POZNAMEK:
            potiz = f"v paměti by bylo {pocet} poznámek, strop je {PAMET_POZNAMEK}"
    if potiz and not (stary is not None and len(novy) < len(stary)):  # zkrácení staré dlouhé poznámky projde do okna
        return "deny", (f"Paměť Claude: {potiz}. Zkrať to, nebo Markovi navrhni, co vyřadit. Projektové věci, návody a "
                        "poučení patří do báze Second Brain nebo do projektu, ne sem.")
    return "ask", ("Zápis do paměti Claude, kterou dostane každý nový rozhovor. Patří sem jen trvalá osobní věc, "
                   f"ne projekt, návod ani pravidlo ({p}).")

# Veřejný soubor, zápis do něj (ssh přidává hostitele) se neptá.
KNOWN_HOSTS = re.compile(r"/\.ssh/known_hosts[^/]*$")
# Datová úložiště lokálně: domovský adresář a připojená úložiště (gvfs viz in_data).
DATA = [home, "/home", "/root", "/mnt", "/media", "/run/media", "/srv"]
# Datová úložiště vzdáleně (ssh, pct exec): NAS/OMV, domovy, Proxmox, Home Assistant.
DATA_REMOTE = [r"^/(mnt|media|home|export|config)(/|$)", r"^/srv/dev-disk-[^/]*(/|$)",
               r"^/var/lib/(vz|pve)(/|$)", r"^/etc/pve(/|$)"]

def protected(p):
    return not KNOWN_HOSTS.search(p) and any(re.search(x, p) for x in PROTECT)

# Konkrétní chráněná místa (pro mv předka: `mv ~/.config /tmp/c` odnese i ~/.config/marek-hooks).
PROTECT_ROOTS = [home + x for x in ("/.claude/settings.json", "/.claude/hooks", "/.claude/plugins", "/.config/marek-hooks",
                                    "/.local/state/marek-hooks", "/.ssh", "/.gnupg", "/.gemini/AGENTS.md", "/.gemini/GEMINI.md",
                                    "/.gemini/config/AGENTS.md", "/.gemini/config/GEMINI.md", "/.gemini/config/hooks.json",
                                    "/.gemini/config/rules", "/.gemini/config/plugins", "/.gemini/config/mcp_config.json",
                                    "/.gemini/antigravity-cli/settings.json")] + ["/etc/claude-code"]
if CODEX or AGY:
    PROTECT_ROOTS += [codex_home, home + "/.codex", "/etc/codex"]

def in_data(p, remote=False):
    if p == "/" or p.startswith("/*"):
        return True  # kořen (rm -rf /, /*) je vždy riziko
    if remote:
        return any(re.search(x, p) for x in DATA_REMOTE)
    return any(under(p, b) for b in DATA) or bool(re.match(r"^/run/user/\d+/gvfs/", p))

_git_cache = {}

def git_clean(p):
    """Lokálně: cesta (i glob) je v git pracovní kopii sledovaná a čistá, tedy jde vrátit z gitu.
    Čisté = `git status --porcelain --ignored` prázdné (nebo jen __pycache__/.pyc). Chyba či timeout = False."""
    if p not in _git_cache:
        try:
            _git_cache[p] = _git_clean(p)
        except Exception:
            _git_cache[p] = False
    return _git_cache[p]

def _git_clean(p):
    if any(c in p for c in "*?["):
        paths = sorted(glob.glob(p))
    else:
        paths = [p] if os.path.lexists(p) else []
    if not paths or len(paths) > 500:
        return False
    groups = {}
    for q in paths:
        groups.setdefault(os.path.dirname(q), []).append(q)
    if len(groups) > 5:
        return False
    end = time.monotonic() + 3  # celkový rozpočet na jednu cestu

    def git(dr, *a):
        t = end - time.monotonic()
        if t <= 0:
            raise subprocess.TimeoutExpired("git", 3)
        return subprocess.run(["git", "--no-optional-locks", "--literal-pathspecs", "-C", dr, *a],
                              capture_output=True, text=True, timeout=t, stdin=subprocess.DEVNULL,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    for dr, ps in groups.items():
        # sledovaná: každá z cest musí odpovídat něčemu v indexu
        if git(dr, "ls-files", "--error-unmatch", "--", *ps).returncode != 0:
            return False
        st = git(dr, "status", "--porcelain", "--ignored", "--", *ps)
        if st.returncode != 0:
            return False
        for ln in st.stdout.splitlines():
            q = ln[3:]
            if "__pycache__" not in q.split("/") and not q.rstrip("/").endswith(".pyc"):
                return False
    return True

def reversible(p, remote=False, use_git=True):
    """Ztrátu dat v cestě p jde vrátit (dočasné místo, projekt, cache, pycache, log, čistý git)."""
    if p == "/dev/null" or any(under(p, b) for b in ("/tmp", "/var/tmp", "/dev/shm")):
        return True
    segs = p.split("/")
    if "__pycache__" in segs or p.endswith(".pyc"):
        return True
    if remote:
        return bool(re.search(r"\.log(\.\d+)?$", p)) or any("claude" in sg.lower() for sg in segs)
    if re.match(r"^/run/user/\d+/", p) and not re.match(r"^/run/user/\d+/(gvfs|doc)(/|$)", p):
        return True  # XDG_RUNTIME_DIR (tmpfs), kromě připojených sdílení
    # Projekt sám vratnost nedokládá (od 0.25.0, Marek 13. 12. 2026: „git musí být pro každý projekt“):
    # v projektu je vratné jen to, co je v gitu sledované a čisté (git_clean níže).
    if (under(p, scratch) or under(p, home + "/.cache")
            or re.match(r"^%s/\.claude/projects/[^/]+/memory(/|$)" % re.escape(home), p)
            or re.match(r"^%s/\.claude/jobs/[^/]+/tmp(/|$)" % re.escape(home), p)):
        return True
    # Příkaz se smyčkou for … in: hodnoty proměnných pojistka spolehlivě nesleduje, git o ničem v něm nerozhoduje (0.27.1)
    return use_git and not re.search(r"\bfor\s+[A-Za-z_]\w*\s+in\b", cmd) and git_clean(p)

def risky(p, remote=False, use_git=True):
    """Okno jen když cesta leží v datovém úložišti A NEJDE VRÁTIT."""
    if KNOWN_HOSTS.search(p):
        return False  # veřejný soubor, ssh do něj zapisuje sám
    return protected(p) or (in_data(p, remote) and not reversible(p, remote, use_git))

# ---------- Edit/Write: Claude Code je umí vrátit (checkpoint), hlídá se jen nastavení a klíče ----------
if tool in ("Edit", "Write", "NotebookEdit"):
    p = os.path.realpath(os.path.expanduser(ti.get("file_path") or ti.get("notebook_path") or ""))
    if protected(p):
        out("ask", f"Změna nastavení/hooků Claude Code nebo klíčů ({p}).")
    if PAMET.match(p):
        out(*pamet_zapis(p))
    finish()

# ---------- tajné soubory (Bash i Read): vzory ----------
SECRET = [r"\.bash_history", r"/\.ssh/", r"\.gnupg", r"\.netrc", r"(^|/)\.env$", r"id_(rsa|ed25519|ecdsa)"]
SECRET.append(r"/\.gemini/config/mcp_config\.json$")  # agy: MCP servery s hlavičkami Authorization
SECRET.append(r"/\.agents/mcp_config\.json$")
if CODEX or AGY:
    SECRET.extend(r"(?:^|\s)%s/auth\.json$" % re.escape(root)
                  for root in {codex_home, home + "/.codex"})
    SECRET.append(r"/\.codex/auth\.json$")
try:
    for ln in open(os.path.expanduser("~/.config/marek-hooks/tajne.txt"), encoding="utf-8"):
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            SECRET.append(ln)
except OSError:
    pass
# Veřejné části ~/.ssh (konfigurace, známé hostitele, veřejné klíče) tajné nejsou.
SECRET_OK = re.compile(r"/\.ssh/(config|known_hosts[^/]*|authorized_keys|[^/]*\.pub)$")

def _ok(rx):
    try:
        re.compile(rx)
        return True
    except re.error:
        return False

def is_secret(a):
    return not SECRET_OK.search(a) and any(re.search(rx, a) for rx in SECRET if _ok(rx))

def file_paths(path):
    absolute = os.path.abspath(os.path.join(cwd, os.path.expanduser(path)))
    return absolute, os.path.realpath(absolute)


if CODEX and tool == "apply_patch":
    for path in codex_transcript.patch_paths(ti.get("command") or ""):
        if any(protected(value) for value in file_paths(path)):
            out("ask", f"Změna nastavení, hooků nebo klíčů ({path}).")
    finish()

if CODEX and tool.startswith("mcp__"):
    method = tool.rsplit("__", 1)[-1]
    if method in ("read_file", "read_text_file", "read_multiple_files", "read_media_file", "read"):
        paths = [ti.get("path"), ti.get("file_path")]
        if isinstance(ti.get("paths"), list):
            paths.extend(ti["paths"])
        for path in paths:
            if isinstance(path, str) and any(is_secret(p) for p in (path, *file_paths(path))):
                out("ask", "Čtení tajného souboru (klíče, historie, tokeny).")
    elif method in ("write_file", "edit_file", "move_file", "delete_file"):
        for key in ("path", "file_path", "source", "destination"):
            path = ti.get(key)
            if isinstance(path, str) and any(protected(value) for value in file_paths(path)):
                out("ask", "Změna nastavení, hooků nebo klíčů přes MCP.")
    finish()

if tool == "Read":
    fp = ti.get("file_path") or ""
    if fp and any(is_secret(x) for x in {fp, os.path.expanduser(fp), os.path.realpath(os.path.expanduser(fp))}):
        out("ask", "Čtení tajného souboru (klíče, historie, tokeny).")
    finish()

if tool != "Bash":
    finish()

cmd = ti.get("command") or ""

if tool == "Bash" and not CODEX and cmd.strip() == OBSLUHA_PRIKAZ:  # režim „odcházím“, viz blok „obsluha“
    _st = _obsluha_stav()
    if _obsluha_min()[0] is None:
        _hl = "echo 'Režim bez obsluhy nezapnut: hlídání je vypnuté (MAREK_OBSLUHA_MIN=off), okna oprávnění budou čekat.' >&2; exit 1"
    elif not _st:
        _hl = "echo 'Režim bez obsluhy nezapnut: hook nezná ID session, okna oprávnění budou čekat.' >&2; exit 1"
    else:
        try:
            import stat, tempfile
            _dir = os.path.dirname(_st)
            os.makedirs(_dir, mode=0o700, exist_ok=True)
            _s = os.lstat(_dir)
            if not stat.S_ISDIR(_s.st_mode) or _s.st_uid != os.getuid():
                raise PermissionError("cizí nebo neplatná složka stavu")
            _fd, _tmpf = tempfile.mkstemp(dir=_dir)
            with os.fdopen(_fd, "w", encoding="utf-8") as _fh:
                _fh.write(repr(time.time()))
            os.replace(_tmpf, _st)  # nahradí i případný odkaz, nenásleduje ho
            _hl = ("echo 'Režim bez obsluhy zapnut: okna oprávnění se nezobrazí, riziková akce se hned zamítne s radou. "
                   "Zruší ho další Markova zpráva.'")
        except OSError as _e:
            _hl = f"echo 'Režim bez obsluhy se nepodařilo zapnout ({type(_e).__name__}), okna oprávnění budou čekat.' >&2; exit 1"
    UPDATED = {**ti, "command": _hl}
    finish()

# ---------- rozklad příkazu na jednoduché příkazy ----------
def strip_heredocs(c):
    """Těla heredoců (<<EOF … EOF) nejsou příkazy shellu, vyhodí se."""
    lines, outl, ends = c.split("\n"), [], []
    for ln in lines:
        if ends:
            t = ln.strip() if ends[0][1] else ln
            if t == ends[0][0]:
                ends.pop(0)
            continue
        outl.append(ln)
        for m in re.finditer(r"<<(-?)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2", ln):
            if not ln[max(0, m.start() - 1):m.start()] == "<":  # <<< je here-string
                ends.append((m.group(3), m.group(1) == "-"))
    return "\n".join(outl)

SEP = {";", "&&", "||", "|", "&", "(", ")", "\n", ";;", "|&", "{", "}", "!"}

OPER = re.compile(r"&>>|&>|<<<|<<-?|>>|>&|<&|>\||<>|&&|\|\||\|&|;;|[()\n;|&<>]")
OPER_CELE = re.compile(r"[()\n;|&<>-]*[()\n;|&<>][()\n;|&<>-]*")

def tokens(c):
    try:
        lx = shlex.shlex(c, posix=True, punctuation_chars="();<>|&\n")
        lx.whitespace = " \t\r"
        lx.whitespace_split = True
        ven = []
        for t in lx:  # „);“, „&&\n“, „)&&“ vrací shlex slepené; další příkaz by se pak neposoudil (do 0.28.2 prošlo rm)
            ven += OPER.findall(t) if len(t) > 1 and OPER_CELE.fullmatch(t) else [t]
        return ven
    except ValueError:
        return c.replace("\n", " ; ").split()

def _konec_subst(c, i):
    """Index „)“, která uzavírá $( začínající před i (hloubka závorek, uvozovky uvnitř se přeskočí)."""
    hloubka, q = 1, ""
    while i < len(c):
        ch = c[i]
        if q:
            if ch == "\\" and q == '"':
                i += 1
            elif ch == q:
                q = ""
        elif ch == "\\":
            i += 1
        elif ch in "'\"":
            q = ch
        elif ch == "(":
            hloubka += 1
        elif ch == ")":
            hloubka -= 1
            if not hloubka:
                return i
        i += 1
    return len(c)


MKTEMP = re.compile(r"^\s*mktemp(\s+(-[dqu]+|--directory|--quiet|--dry-run))*\s*$")


def substituce(c):
    """$(…) a `…` mimo apostrofy (i v uvozovkách): vnitřek vrátí jako samostatné příkazy, v textu nechá zástupné
    slovo $__SUBST__ (neznámá hodnota, jako dřív u $ před závorkou). $(( … )) je aritmetika, zůstává."""
    res, subs, i, q = [], [], 0, ""
    while i < len(c):
        ch = c[i]
        if q == "'":
            q = "" if ch == "'" else q
        elif ch == "\\":
            res.append(c[i:i + 2])
            i += 2
            continue
        elif ch == "'" and not q:
            q = "'"
        elif ch == '"':
            q = "" if q else '"'
        elif c.startswith("$(", i) and not c.startswith("$((", i):
            j = _konec_subst(c, i + 2)
            subs.append(c[i + 2:j])
            # $(mktemp), $(mktemp -d) bez šablony a bez -p: cesta v /tmp (vratné místo), ne neznámá hodnota;
            # jinak by běžný úklid `T=$(mktemp -d); …; rm -rf $T` otevíral okno
            res.append("/tmp/__mktemp__" if MKTEMP.match(c[i + 2:j]) else "$__SUBST__")
            i = j + 1
            continue
        elif ch == "`":
            j = i + 1
            while j < len(c) and c[j] != "`":
                j += 2 if c[j] == "\\" else 1
            subs.append(c[i + 1:j])
            res.append("$__SUBST__")
            i = j + 1
            continue
        res.append(ch)
        i += 1
    return "".join(res), subs


def simple_commands(c):
    cur, res = [], []
    c, subs = substituce(strip_heredocs(c))
    for sub in subs:
        res.extend(simple_commands(sub))
    for t in tokens(c):
        if t in SEP or t in ("then", "do", "else", "elif", "fi", "done", "if", "while", "until"):
            if cur:
                res.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        res.append(cur)
    return res

VARS = {"HOME": home}
if CODEX and os.environ.get("CODEX_HOME"):
    VARS["CODEX_HOME"] = codex_home

def expand(w):
    # ${X:-výchozí} / ${X-výchozí}: známá hodnota X, jinak výchozí (např. ${XDG_RUNTIME_DIR:-/tmp})
    w = re.sub(r"\$\{(\w+):?-([^}$`]*)\}", lambda m: VARS.get(m.group(1)) or os.environ.get(m.group(1)) or m.group(2), w)
    w = re.sub(r"\$\{(\w+)\}|\$(\w+)", lambda m: VARS.get(m.group(1) or m.group(2), m.group(0)), w)
    return w

def _abs(w, ecwd, remote):
    """Absolutní cesta ze slova; ~ vzdáleně = domov neznámého stroje (bere se jako /home/~, tedy data)."""
    if w == "~" or w.startswith("~/"):
        w = (("/home/~" if remote else home) + w[1:])
    elif w.startswith("~") and not remote:
        w = os.path.expanduser(w)
    if not os.path.isabs(w):
        if not ecwd:
            return None  # cwd neznámé: relativní cestu nelze určit
        w = os.path.join(ecwd, w)
    # Vzdálené cesty se neřeší přes symlinky tohoto stroje.
    return os.path.normpath(w) if remote else os.path.realpath(w)

def real(w, ecwd, remote=False):
    w = expand(w)
    if "$" in w or "`" in w:
        return None  # neznámá proměnná: místo nelze určit
    return _abs(w, ecwd, remote)

def need_window(w, ecwd, remote):
    """Mazání/přepis cesty `w`: vrátí popis, když to má vyvolat okno (v datech a nejde vrátit), jinak None."""
    p = real(w, ecwd, remote)
    if p is not None:
        return p if risky(p, remote) else None
    # neznámá proměnná: rozhodne pevný začátek cesty před prvním `$`; bez něj nelze určit = okno
    pre = re.split(r"[$`]", expand(w), 1)[0]
    if not pre:
        return w
    base = _abs(pre[:pre.rfind("/") + 1] or ".", ecwd, remote)
    if base is None or base == "/":
        return w
    return w if risky(base, remote, use_git=False) else None

def keeps_target(head, args):
    """`cp`/`mv` s -n (--no-clobber) existující cíl nechá: nic se neztratí, okno není třeba (0.19.0).
    Jen když jsou všechny volby z krátkého seznamu voleb bez hodnoty (-n, -v, u cp i -a -r -R -p); cokoli jiného
    (-i, -f, -u, --update, -b, -S, -t, --) může -n zrušit nebo změnit, pak rozhodne běžná kontrola. Zálohy (-b)
    výjimku nedávají: VERSION_CONTROL=off je vypne (křížová kontrola 10. 12. 2026)."""
    if head not in ("cp", "mv"):
        return False
    povolene = "nv" + ("arRp" if head == "cp" else "")
    n = False
    for a in args:
        if a == "--no-clobber":
            n = True
        elif a.startswith("-") and a != "-":
            if a.startswith("--") or any(ch not in povolene for ch in a[1:]):
                return False
            n |= "n" in a
    return n


def numbered_backup(head, args):
    """`cp`/`mv`/`install` s výslovným `--backup=numbered` (nebo `t`) starý cíl uchová jako `soubor.~N~`: přepis jde
    vrátit, okno není třeba (fedoraNTB 11. 12. 2026). Výslovný způsob platí i při VERSION_CONTROL=off (ověřeno na GNU
    coreutils 9.10), samotné -b ne, a `simple`/`never` přepíše starší zálohu `soubor~`: proto jen numbered/t a žádná jiná
    volba zálohy (ani -b ve shluku krátkých voleb)."""
    if head not in ("cp", "mv", "install"):
        return False
    ok = False
    for a in args:
        if a.startswith("--backup"):
            if a in ("--backup=numbered", "--backup=t"):
                ok = True
            else:
                return False
        elif a.startswith("-") and not a.startswith("--") and "b" in a[1:]:
            return False
    return ok


WRAP_OPT = {"sudo": {"-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-U"},
            "timeout": {"-s", "-k", "--signal", "--kill-after"},
            "nice": {"-n"}, "ionice": {"-c", "-n"}, "stdbuf": {"-i", "-o", "-e"}, "nohup": set(), "env": {"-u", "-C"},
            "command": set(), "exec": set(), "time": set(), "doas": {"-u"}, "chronic": set(), "setsid": set(),
            "flock": {"-w", "-E", "--timeout", "--conflict-exit-code"}, "xargs": {"-n", "-I", "-d", "-P", "-L", "-a", "-s", "-E"}}

DESTR_GIT = re.compile(r"^git\b.*\s(reset\s+--hard|clean\s+-\S*f|branch\s+-D|push\s.*(--force|\s-f\b)|"
                       r"checkout\s+--\s|restore\s|stash\s+(drop|clear))")
DISK = re.compile(r"^(mkfs\S*|wipefs|parted|fdisk|sfdisk|sgdisk|blkdiscard|vgremove|lvremove|pvremove)$")

# Příkazy, které tajný soubor jen použijí nebo vypíšou jeho jméno, ne obsah.
NONREAD = {"ls", "stat", "ssh", "ssh-add", "ssh-keygen", "chmod", "chown", "test", "[", "file", "du",
           "find", "mkdir", "touch", "sftp", "git", "realpath", "readlink", "basename", "dirname", "mosh",
           "ssh-copy-id"}

problems = []
# 0.19.1: přepis přesměrováním do neznámé cesty Marka neruší oknem: deny s návodem, agent si příkaz přepíše sám
# (Marek 10. 12.: „to prostě musí být už vyřešené… omezuješ mi v práci“). Okno jen, když je i jiný problém.
rewrite = []
OBCHAZI = "git push bez háčku gitu"  # kontrola dokumentace je v .git/hooks/pre-push, viz dokumentace.py
LAUNCHES = []  # spuštění agentů v příkazu (claude -p, codex exec): [(model, False)], posoudí dohoda_agentu

# Volby Codexu s hodnotou před podpříkazem (codex --help, 0.171.0); slouží jen k nalezení podpříkazu exec / e.
CODEX_OPT = {"-c", "--config", "--enable", "--disable", "--remote", "--remote-auth-token-env", "-i", "--image", "-m",
             "--model", "--local-provider", "-p", "--profile", "-s", "--sandbox", "-C", "--cd", "--add-dir", "-a",
             "--ask-for-approval"}


SSH_OPT = {"-B", "-b", "-c", "-D", "-E", "-e", "-F", "-I", "-i", "-J", "-L", "-l", "-m", "-O", "-o", "-P", "-p", "-Q",
           "-R", "-S", "-W", "-w"}
HELP = {"-h", "--help", "-V", "-v", "--version"}  # nápověda a verze nejsou spuštění agenta


AGY_PRINT = ("-p", "--print", "--prompt")  # agy --help 1.5.30: běh jednoho zadání bez obsluhy


def model_volba(args, jmena, config=False):
    """Model z voleb (poslední vyhrává): --model X, --model=X, u Codexu i -m X, -mX, -c/--config model=X, -cmodel=X,
    --config=model=X; "" = neuveden."""
    model = ""
    for i, a in enumerate(args):
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if a in jmena:
            model = nxt
        elif "=" in a and a.split("=", 1)[0] in jmena:
            model = a.split("=", 1)[1]
        elif config and re.fullmatch(r"-m[^-=].*", a):
            model = a[2:]
        if config:
            val = nxt if a in ("-c", "--config") else a[2:] if re.fullmatch(r"-c[^-].*", a) \
                else a[9:] if a.startswith("--config=") else ""
            if val.startswith("model="):
                model = val[6:]
    return expand(model).strip().strip("'\"")


def codex_exec(args):
    """Neinteraktivní běh Codexu: exec / e (alias podle codex --help) a review („Run a code review non-interactively“)
    jako první podpříkaz za globálními volbami; s nápovědou nebo verzí to spuštění není."""
    i = 0
    while i < len(args):
        if args[i] in CODEX_OPT:
            i += 2
        elif args[i].startswith("-"):
            i += 1
        else:
            return args[i] in ("exec", "e", "review") and not any(a in HELP for a in args)
    return False


def check(words, ecwd, remote):
    """Jeden jednoduchý příkaz; vrátí nový efektivní cwd (cd)."""
    # přiřazení VAR=… na začátku
    while words and re.match(r"^[A-Za-z_]\w*=", words[0]):
        k, v = words[0].split("=", 1)
        VARS[k] = expand(v)
        words = words[1:]
    # for VAR in SLOVA (0.15.1): proměnná smyčky = společný adresář slov + „*“ (např. data/*.csv -> data/*.csv),
    # aby `mv x $f` uvnitř smyčky šlo posoudit podle místa. Bez slov, se `$(…)`/`$` nebo `for ((…))` zůstane neznámá.
    if words and words[0] == "for":
        if len(words) >= 4 and re.match(r"^[A-Za-z_]\w*$", words[1]) and words[2] == "in":
            items = [expand(w) for w in words[3:]]
            if items and not any("$" in w or "`" in w for w in items):
                pre = os.path.commonprefix(items) if len(items) > 1 else items[0]
                if len(items) > 1:
                    pre = pre[:pre.rfind("/") + 1] + "*" if "/" in pre else "*"
                VARS[words[1]] = pre
            else:
                VARS.pop(words[1], None)
        return ecwd
    if words and words[0] in ("export", "local", "declare", "readonly"):
        for w in words[1:]:
            if re.match(r"^[A-Za-z_]\w*=", w):
                k, v = w.split("=", 1)
                VARS[k] = expand(v)
        return ecwd
    # obaly: sudo, timeout 10, env A=b, xargs …
    stdin_targets = False
    while words and words[0] in WRAP_OPT:
        w0 = words.pop(0)
        stdin_targets |= w0 == "xargs"
        while words and (words[0].startswith("-") or re.match(r"^[A-Za-z_]\w*=", words[0])
                         or (w0 == "timeout" and re.match(r"^(\d+\.?\d*|\.\d+)[smhd]?$", words[0]))):
            o = words.pop(0)
            if o in WRAP_OPT[w0] and words:
                words.pop(0)
        if w0 == "flock" and words:  # flock [volby] soubor příkaz… / flock soubor -c 'příkaz'
            words.pop(0)
            if words and words[0] in ("-c", "--command"):
                words = ["sh", "-c"] + words[1:]
    if not words:
        return ecwd
    head = os.path.basename(words[0])
    args = words[1:]
    # spuštění agenta (0.18.0): model posoudí dohoda o agentech po rozboru celého příkazu
    # od 0.29.0 i `claude --bg`: agent na pozadí bez posouzení modelu prošel
    if head == "claude" and any(a in ("-p", "--print", "--bg", "--background") for a in args) and not any(a in HELP for a in args):
        LAUNCHES.append((model_volba(args, ("--model",)), False))
        if any(a == "--fallback-model" or a.startswith("--fallback-model=") for a in args):
            LAUNCHES.append((model_volba(args, ("--fallback-model",)), False))  # záložní model posoudí dohoda také
    elif head == "codex" and codex_exec(args):
        LAUNCHES.append((model_volba(args, ("-m", "--model"), config=True), False))
    elif head == "agy" and args[:1] in (["plugin"], ["plugins"], ["mcp"]) and len(args) > 1 \
            and args[1] in ("install", "uninstall", "import", "enable", "disable", "add", "remove") \
            and not any(a in HELP for a in args):
        problems.append(f"změna pluginů nebo MCP serverů Antigravity (agy {args[0]} {args[1]})")
    elif head == "agy" and any(a in AGY_PRINT or a.split("=", 1)[0] in AGY_PRINT for a in args) \
            and not any(a in HELP for a in args):
        # Antigravity CLI bez obsluhy (0.24.0); bez --model by běžel výchozí model z nastavení agy
        LAUNCHES.append((model_volba(args, ("--model",)), False))

    # vnořený shell a vzdálené příkazy
    if head in ("bash", "sh", "zsh", "dash"):
        # volby až po první slovo bez „-“/„+“ (to je s -c příkaz); -c i sloučené (-lc, -ec), -o/-O s hodnotou
        has_c, i = False, 0
        while i < len(args) and args[i][:1] in ("-", "+") and args[i] != "--":
            has_c |= bool(re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", args[i]))
            i += 2 if args[i] in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file") else 1
        i += i < len(args) and args[i] == "--"
        if has_c:
            if i < len(args):
                run_all(args[i], ecwd, remote)
            return ecwd
    if head == "ssh":
        # volby (s hodnotou podle man ssh) jen před hostitelem; za hostitelem je vše vzdálený příkaz (ssh ho spojí mezerou)
        i = 0
        while i < len(args) and args[i].startswith("-"):
            i += 2 if args[i] in SSH_OPT else 1
        if i + 1 < len(args):
            run_all(" ".join(args[i + 1:]), "/", True)
    if head == "pct" and args[:1] == ["exec"] and "--" in args:
        rest = args[args.index("--") + 1:]
        if rest:
            check(rest, "/", True)
        return ecwd
    if head == "cd":
        if args and args[0] != "-":
            return real(args[0], ecwd, remote)  # neznámý cíl = neznámé cwd (relativní cesty pak vyvolají okno)
        return "/home/~" if remote else home

    # redirekce: > přepíše, >> připojí
    clean, i = [], 0
    while i < len(args):
        a = args[i]
        if re.fullmatch(r"[0-9]*[<>&]+\|?", a) and ">" in a and i + 1 < len(args):  # i >| (přepis přes noclobber)
            tgt = args[i + 1]
            i += 2
            if a.endswith("&") or re.fullmatch(r"\d+", tgt) or tgt == "-":
                continue  # 2>&1
            p = real(tgt, ecwd, remote)
            if p is None:
                if ">>" not in a and need_window(tgt, ecwd, remote):
                    rewrite.append(f"přepis souboru s neznámou cestou ({tgt})")
                continue
            if protected(p):
                problems.append(f"zápis do nastavení Claude nebo klíčů ({p})")
            elif not remote and PAMET.match(p):
                rewrite.append(PAMET_PRIKAZ)
            elif ">>" not in a and risky(p, remote) and (remote or os.path.isfile(p)):
                problems.append(f"přepis souboru v datech, který nejde vrátit ({p})")
            continue
        if re.fullmatch(r"[0-9]*<+", a) and i + 1 < len(args):
            if not remote and a.endswith("<"):
                path = args[i + 1]
                if is_secret(path) or is_secret(real(path, ecwd) or ""):
                    problems.append("čtení tajného souboru (klíče, historie, tokeny)")
            i += 2
            continue
        clean.append(a)
        i += 1
    args = clean
    pos = [a for a in args if not a.startswith("-")]
    if "--" in args:
        pos = [a for a in args[:args.index("--")] if not a.startswith("-")] + args[args.index("--") + 1:]

    if head == "git" and not remote and "push" in args and ("--no-verify" in args or any("core.hookspath" in a.lower() for a in args)):
        rewrite.append(OBCHAZI)

    if head in ("cp", "mv", "install", "ln") and not remote:  # -tSLOŽKA a --target-directory=SLOŽKA (jen paměť, 0.30.0)
        for a in args:
            m = re.match(r"^(?:--target-directory=|-t)(.+)$", a)
            if m and PAMET.match(real(m.group(1), ecwd) or ""):
                rewrite.append(PAMET_PRIKAZ)

    def must_be_safe(paths, what):
        bad = [x for x in (need_window(w, ecwd, remote) for w in paths) if x]
        if bad:
            problems.append(f"{what}: {', '.join(bad[:3])}")

    # (a) mazání
    if head in ("rm", "rmdir", "unlink", "shred", "srm"):
        if pos:
            must_be_safe(pos, "nevratné mazání dat")
        elif stdin_targets and (not ecwd or risky(ecwd, remote)):
            problems.append("nevratné mazání souborů ze vstupu (xargs) v datovém úložišti")
    elif head == "truncate":
        must_be_safe([a for j, a in enumerate(args) if not a.startswith("-")
                      and not (j and args[j - 1] in ("-s", "--size", "-r", "--reference"))], "nevratné zkrácení souboru")
    elif head == "find" and ("-delete" in args or any(a in ("rm", "/bin/rm") for a in args)):
        starts = [a for a in args if not a.startswith(("-", "(", ")", "!"))][:1] or ["."]
        must_be_safe(starts, "find -delete na datech, která nejdou vrátit")
    elif head == "rsync" and any(a.startswith("--delete") or a.startswith("--remove-source") for a in args):
        if pos and ":" not in pos[-1]:
            must_be_safe(pos[-1:], "rsync --delete na datech, která nejdou vrátit")
    elif head in ("mv", "cp", "install", "ln") and len(pos) >= 2:
        # přepis cíle (existující soubor v datech) a u mv i odebrání zdroje z dat
        t_dir = next((args[j + 1] for j, a in enumerate(args) if a in ("-t", "--target-directory") and j + 1 < len(args)), None)
        dst = t_dir or pos[-1]
        srcs = pos if t_dir else pos[:-1]
        keeps = head != "ln" and (keeps_target(head, args) or numbered_backup(head, args))
        dp = real(dst, ecwd, remote)
        if dp is not None:
            targets = [os.path.join(dp, os.path.basename(x.rstrip("/"))) for x in srcs] \
                if not remote and os.path.isdir(dp) else [dp]
            for tp in targets:
                if protected(tp):
                    problems.append(f"zápis do nastavení Claude nebo klíčů ({tp})")
                elif not remote and PAMET.match(tp):
                    rewrite.append(PAMET_PRIKAZ)
                elif head != "ln" and not keeps and risky(tp, remote) and (remote or os.path.isfile(tp)):
                    problems.append(f"{head} přepíše soubor v datech, který nejde vrátit ({tp})")
        elif head != "ln" and need_window(dst, ecwd, remote):
            problems.append(f"{head} do cesty s neznámou proměnnou ({dst})")
        if head == "mv":
            for s in srcs:
                sp = real(s, ecwd, remote)
                if sp is not None and (protected(sp) or (not remote and any(under(r, sp) for r in PROTECT_ROOTS))
                                       or os.path.basename(sp.rstrip("/")) == ".agents"):
                    problems.append(f"přesun nastavení Claude nebo klíčů ({sp})")
    elif head in ("sed", "perl") and any(re.match(r"^-[a-zA-Z]*i", a) or a.startswith("--in-place") for a in args):
        files = pos[1:] if head == "sed" and not any(a in ("-e", "-f") or a.startswith("--expression") for a in args) else pos
        if head == "perl":  # skript není soubor: lokálně existující cesty, vzdáleně cesty vypadající jako cesty
            files = [a for a in pos if (re.match(r"^[~/.]", a) if remote else os.path.exists(real(a, ecwd) or ""))]
        for w in files:
            p = real(w, ecwd, remote)
            if p is None:
                continue
            if protected(p):
                problems.append(f"úprava nastavení Claude nebo klíčů ({p})")
            elif not remote and PAMET.match(p):
                rewrite.append(PAMET_PRIKAZ)
            elif risky(p, remote):
                problems.append(f"úprava souboru na místě v datech, který nejde vrátit ({p})")
    elif head == "tee":
        for w in pos:
            p = real(w, ecwd, remote)
            if p is None:
                continue
            if protected(p):
                problems.append(f"zápis do nastavení Claude nebo klíčů ({p})")
            elif not remote and PAMET.match(p):
                rewrite.append(PAMET_PRIKAZ)
            elif not any(a in ("-a", "--append") for a in args) and risky(p, remote) and (remote or os.path.isfile(p)):
                problems.append(f"tee přepíše soubor v datech, který nejde vrátit ({p})")
    elif DISK.match(head) or (head == "dd" and any(a.startswith("of=/dev/") for a in args)) \
            or (head == "cryptsetup" and any(a in ("luksFormat", "erase", "luksErase") for a in args)):
        problems.append(f"operace s diskem, která ničí data ({head})")
    elif head == "git" and DESTR_GIT.search(" ".join(words)):
        repo = ecwd
        if "-C" in args and args.index("-C") + 1 < len(args):
            repo = real(args[args.index("-C") + 1], ecwd, remote) or ""
        if not (repo and (under(repo, scratch) or under(repo, "/tmp"))):
            problems.append("git: destruktivní operace (reset --hard, clean -f, branch -D, push --force, checkout --, restore)")

    # (b) čtení tajných souborů
    if not remote and head not in NONREAD:
        for j, a in enumerate(args):
            if j and args[j - 1] == "-i" and head in ("scp", "rsync", "sftp", "ssh"):
                continue
            if is_secret(a) or is_secret(real(a, ecwd) or ""):
                problems.append("čtení tajného souboru (klíče, historie, tokeny)")
                break
    return ecwd


def run_all(c, ecwd, remote):
    for words in simple_commands(c):
        ecwd = check(list(words), ecwd, remote)


try:
    run_all(cmd, cwd, False)
except Exception:
    if re.search(r"\b(claude|codex|agy)\b", cmd):  # mohl by to být běh agenta: zavřít, ne pustit (0.18.0)
        out("deny", "Příkaz se nepodařilo rozebrat, spusť ho jednodušeji (agenta s výslovným --model / -m).")
    if problems or rewrite:  # riziko zjištěné před chybou rozboru neztratit (0.27.1)
        out("ask", "Riziková akce: " + "; ".join(list(dict.fromkeys(problems + rewrite))[:3]) + " (zbytek příkazu se nepodařilo rozebrat).")
    sys.exit(0)  # chyba skriptu: fail-open bez allow

if LAUNCHES and EVENT == "PreToolUse":  # v PermissionRequest (Codex) už posouzeno, nepočítat dvakrát
    SYSMSG = dohoda_agentu(LAUNCHES)
if OBCHAZI in rewrite:
    out("deny", "Kontrolu dokumentace při git push neobcházej (--no-verify, core.hooksPath). Oprav, co hlásí, a pošli znovu.")
if PAMET_PRIKAZ in rewrite:
    out("deny", "Do paměti Claude nezapisuj příkazem. Navrhni Markovi znění a po jeho „ano“ ho zapiš nástrojem Write, "
        "ať ho vidí v okně. Patří tam jen trvalá osobní věc; projektové věci do báze Second Brain nebo do projektu.")
if problems:
    seen = list(dict.fromkeys(problems + rewrite))
    out("ask", "Riziková akce: " + "; ".join(seen[:3]) + ".")
if rewrite:
    out("deny", "Pojistka: " + "; ".join(list(dict.fromkeys(rewrite))[:3]) + ". Marka tím neotravuj: cíl přesměrování "
        "(>, >|) napiš doslovnou cestou, bez $(…), `…` a proměnných. Potřebuješ-li vypočtenou cestu, nejdřív ji vypiš "
        "a v dalším příkazu ji zapiš doslova. Pojistku neobcházej.")
finish()
