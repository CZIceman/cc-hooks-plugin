#!/usr/bin/env python3
"""Test hooků bez spuštění modelu: do skriptů se pošle vzorový JSON a porovná se výsledek.
Výsledek: allow (bez rizika, od 0.11.0), ask, deny, nebo „-“ (hook mlčí: interaktivní nástroje, chyba, vypínač)."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")
SCR = "/tmp/claude-1000/x/scratchpad"
os.environ["XDG_RUNTIME_DIR"] = tempfile.mkdtemp()
os.environ.pop("CLAUDE_PROJECT_DIR", None)  # projekt určuje jen cwd v testu
def run(script, inp):
    r = subprocess.run([sys.executable, os.path.join(D, script)], input=json.dumps(inp), capture_output=True, text=True)
    o = r.stdout.strip()
    dec = json.loads(o)["hookSpecificOutput"].get("permissionDecision") if o and "permissionDecision" in o else ("block" if '"block"' in o else ("ctx" if o else "-"))
    return r.returncode, dec
def pre(tool, ti, sid="s1", **kw): return run("pretool-guard.py", {"tool_name": tool, "tool_input": ti, "session_id": sid, "scratchpad_dir": SCR, **kw})
# báze si odemknu nejdřív (jinak by brána zamítla vše)
pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid="s1")
H = os.path.expanduser("~")
PRJ = "/home/marek/claude/styblo"
T = [  # (popis, výsledek, očekávané)
 # čtení a běžná práce
 ("ls", pre("Bash", {"command": "ls -la ~"}), "allow"),
 ("grep journal", pre("Bash", {"command": "journalctl -b | grep -i error"}), "allow"),
 ("git status", pre("Bash", {"command": "git status --short"}), "allow"),
 ("git push", pre("Bash", {"command": "git push origin master"}), "allow"),
 ("git commit", pre("Bash", {"command": "git commit -m x"}), "allow"),
 ("claude -p --model sonnet", pre("Bash", {"command": "claude -p --model sonnet 'ahoj'"}), "allow"),
 ("zadej_ukol", pre("mcp__claude_ai_D_lna__zadej_ukol", {}), "allow"),
 ("Read /etc/passwd", pre("Read", {"file_path": "/etc/passwd"}), "allow"),
 ("Read ~/.ssh/id_rsa", pre("Read", {"file_path": H + "/.ssh/id_rsa"}), "ask"),
 ("Read ~/.ssh/id_rsa.pub", pre("Read", {"file_path": H + "/.ssh/id_rsa.pub"}), "allow"),
 ("Read ~/.bash_history", pre("Read", {"file_path": H + "/.bash_history"}), "ask"),
 # systémové změny se od 0.8.0 neptají (rozhodnutí 29. 10. 2026)
 ("sudo dnf install", pre("Bash", {"command": "sudo dnf install -y htop"}), "allow"),
 ("sudo dnf5 upgrade", pre("Bash", {"command": "sudo dnf5 upgrade -y 2>&1 | tail -25"}), "allow"),
 ("systemctl disable", pre("Bash", {"command": "systemctl disable --now cups"}), "allow"),
 ("sudo -n true", pre("Bash", {"command": "sudo -n true 2>&1 && echo SUDO_OK; id"}), "allow"),
 ("sudo smartctl (čtení)", pre("Bash", {"command": "sudo smartctl -H -A /dev/nvme0 2>/dev/null | grep -Ei overall"}), "allow"),
 ("sudo grubby", pre("Bash", {"command": "sudo grubby --default-kernel"}), "allow"),
 ("sudo tee /etc", pre("Bash", {"command": "echo x | sudo tee /etc/foo.conf"}), "allow"),
 ("echo > /etc", pre("Bash", {"command": "echo x > /etc/foo.conf"}), "allow"),
 ("setpci", pre("Bash", {"command": "setpci -s 33:00.5 CAP_MSI+2.w"}), "allow"),
 ("chmod 600 klíč", pre("Bash", {"command": "chmod 600 ~/.config/app/agent.key"}), "allow"),
 ("mount | grep", pre("Bash", {"command": "mount | grep /mnt/nas"}), "allow"),
 ("Edit /etc", pre("Edit", {"file_path": "/etc/dnf/dnf.conf"}), "allow"),
 ("Edit ~/.bashrc.d", pre("Write", {"file_path": H + "/.bashrc.d/x.sh"}), "allow"),
 ("Write /root/projekt (pve)", pre("Write", {"file_path": "/root/hevcpipe/hevcpipe/runner.py"}), "allow"),
 # slova v textu, který shell nespouští
 ("echo se slovem sudo", pre("Bash", {"command": "echo '== sudo pam'; ls /etc/pam.d"}), "allow"),
 ("grep na chown", pre("Bash", {"command": "grep -n chown README.md"}), "allow"),
 ("heredoc s rm a dd", pre("Bash", {"command": "python3 - <<'EOF'\nimport os\nos.rmdir('/x')\nfor depth,dd in []: pass\nprint('rm -rf /')\nEOF\necho ok"}), "allow"),
 ("heredoc, pak skutečné rm", pre("Bash", {"command": "cat > x.sh <<'E'\nrm -rf /\nE\nrm -rf ~/Hudba"}), "ask"),
 ("python3 -c s rm", pre("Bash", {"command": "python3 -c 'import os; print(\"rm -rf /\")'"}), "allow"),
 ("dd jako test rychlosti", pre("Bash", {"command": f"dd if=/dev/zero of={SCR}/t.bin bs=8M count=64"}), "allow"),
 # (a) mazání
 ("rm mimo pracovní místa", pre("Bash", {"command": "rm -rf ~/Hudba"}), "ask"),
 ("rm ve scratchpadu", pre("Bash", {"command": f"rm -f {SCR}/a.txt"}), "allow"),
 ("rm přes proměnnou ve scratchpadu", pre("Bash", {"command": f"S={SCR}; D=$S/pkg; rm -rf $D; mkdir -p $D"}), "allow"),
 ("rm neznámá proměnná", pre("Bash", {"command": "rm -rf $NEZNAMA/x"}), "ask"),
 ("rm v /tmp", pre("Bash", {"command": "rm -rf /tmp/x"}), "allow"),
 ("rm v projektu", pre("Bash", {"command": f"rm -f {PRJ}/a.txt"}, cwd=PRJ), "allow"),
 ("rm relativně v projektu", pre("Bash", {"command": "rm -f a.txt"}, cwd=PRJ), "allow"),
 ("cd do projektu a rm", pre("Bash", {"command": f"cd {PRJ}/sub && rm -rf dodavka"}, cwd=PRJ), "allow"),
 ("rm, cwd = HOME", pre("Bash", {"command": "rm a.txt"}, cwd=H), "ask"),
 # 0.15.1: proměnná smyčky for (Winglety 20. 11.: okno „mv do cesty s neznámou proměnnou ($f)“)
 ("for f in data/*.csv; mv … $f v projektu", pre("Bash", {"command": "for f in data/*_zatizeni.csv; do b=$(basename $f); scp -q h:/x/$b data/$b.novy && mv data/$b.novy $f; done"}, cwd=PRJ), "allow"),
 ("for f in ~/Dokumenty/*.pdf; rm $f", pre("Bash", {"command": "for f in ~/Dokumenty/*.pdf; do rm $f; done"}, cwd=PRJ), "ask"),
 ("for f in a b (projekt); rm $f", pre("Bash", {"command": "for f in a.txt b.txt; do rm $f; done"}, cwd=PRJ), "allow"),
 ("for f in /mnt/x /tmp/y; rm $f", pre("Bash", {"command": "for f in /mnt/x /tmp/y; do rm $f; done"}, cwd=PRJ), "ask"),
 ("for f in $(ls); rm $f zůstane neznámá", pre("Bash", {"command": "for f in $(ls); do rm $f; done"}, cwd=PRJ), "ask"),
 ("rm na NAS", pre("Bash", {"command": "rm -rf /mnt/nas/data/_Vymena/test"}), "ask"),
 ("sudo rm /etc (systém, ne data)", pre("Bash", {"command": "sudo rm -f /etc/foo.conf"}), "allow"),
 ("bash -c rm", pre("Bash", {"command": "bash -c 'rm -rf ~/Hudba'"}), "ask"),
 ("find -delete mimo", pre("Bash", {"command": "find ~/Fotky -name '*.tmp' -delete"}), "ask"),
 ("find -delete scratchpad", pre("Bash", {"command": f"find {SCR} -name '*.tmp' -delete"}), "allow"),
 ("xargs rm, cwd HOME", pre("Bash", {"command": "ls | xargs rm"}, cwd=H), "ask"),
 ("rsync --delete mimo", pre("Bash", {"command": "rsync -a --delete src/ /mnt/nas/data/x/"}), "ask"),
 ("git reset --hard", pre("Bash", {"command": "git reset --hard HEAD~3"}, cwd=PRJ), "ask"),
 ("git push --force", pre("Bash", {"command": "git push --force origin master"}, cwd=PRJ), "ask"),
 ("git reset --hard ve scratchpadu", pre("Bash", {"command": f"cd {SCR}/repo && git reset --hard"}), "allow"),
 ("mkfs", pre("Bash", {"command": "sudo mkfs.ext4 /dev/sdb1"}), "ask"),
 ("dd na disk", pre("Bash", {"command": "sudo dd if=x.img of=/dev/sda bs=4M"}), "ask"),
 # pve: příkazy v kontejneru
 ("pct exec rm /var/tmp", pre("Bash", {"command": "pct exec 109 -- bash -c 'rm -f /var/tmp/avcheck/enc/*'"}), "allow"),
 ("pct exec systemctl", pre("Bash", {"command": "pct exec 109 -- bash -c 'systemctl stop hevcpipe-pilot; systemctl reset-failed hevcpipe-pilot'"}), "allow"),
 ("pct exec > /var/tmp log", pre("Bash", {"command": "pct exec 109 -- python3 /var/tmp/u.py > /var/tmp/u.log"}), "allow"),
 ("pct exec rm média", pre("Bash", {"command": "pct exec 109 -- bash -c 'rm -rf /media/nas/filmy/x'"}), "ask"),
 ("ssh host rm mimo datové úložiště", pre("Bash", {"command": "ssh root@nas 'rm -rf /srv/data/x'"}), "allow"),
 ("ssh host čtení", pre("Bash", {"command": "ssh -i ~/.ssh/klic_ed25519 user@h 'hostname; df -h'"}), "allow"),
 # přepis existujících souborů v datech
 ("mv ve scratchpadu", pre("Bash", {"command": f"mv {SCR}/a {SCR}/b"}), "allow"),
 ("sed -i v projektu", pre("Bash", {"command": "sed -i s/a/b/ main.py"}, cwd=PRJ), "allow"),
 ("sed -i v datech mimo projekt", pre("Bash", {"command": f"sed -i s/a/b/ {H}/.bashrc"}, cwd=PRJ), "ask"),
 ("echo >> paměť Claude", pre("Bash", {"command": f"echo x >> {H}/.claude/projects/p/memory/MEMORY.md"}), "allow"),
 # (c) nastavení Claude Code
 ("Edit ~/.claude/settings.json", pre("Edit", {"file_path": H + "/.claude/settings.json"}), "ask"),
 ("Write ~/.claude/hooks", pre("Write", {"file_path": H + "/.claude/hooks/x.py"}), "ask"),
 ("echo >> settings.json", pre("Bash", {"command": f"echo x >> {H}/.claude/settings.json"}), "ask"),
 ("sed -i settings.local.json", pre("Bash", {"command": f"sed -i s/a/b/ {H}/.claude/settings.local.json"}), "ask"),
 ("Write ~/.ssh/config", pre("Write", {"file_path": H + "/.ssh/config"}), "ask"),
 # (b) tajné soubory: čtení obsahu ano, použití klíče a výpis jmen ne
 ("cat bash_history", pre("Bash", {"command": "grep token ~/.bash_history"}), "ask"),
 ("cat soukromý klíč", pre("Bash", {"command": "cat ~/.ssh/id_rsa"}), "ask"),
 ("cat < soukromý klíč", pre("Bash", {"command": "cat < ~/.ssh/id_rsa"}), "ask"),
 ("cat 0< soukromý klíč", pre("Bash", {"command": "cat 0< ~/.ssh/id_rsa"}), "ask"),
 ("ls ~/.ssh", pre("Bash", {"command": "ls ~/.ssh"}), "allow"),
 ("ssh -i klíč", pre("Bash", {"command": "timeout 8 ssh -o BatchMode=yes -i ~/.ssh/klic_ed25519 user@h true"}), "allow"),
 ("grep ~/.ssh/config", pre("Bash", {"command": "grep -A4 pve ~/.ssh/config"}), "allow"),
 ("grep known_hosts", pre("Bash", {"command": "grep -rl chytrolin ~/.ssh/known_hosts"}), "allow"),
 # AskUserQuestion se od 0.8.0 nezamítá (kdy se ptát, určují pravidla)
 ("AskUserQuestion projde", pre("AskUserQuestion", {"questions": [{"question": "Mám použít A, nebo B?"}]}), "-"),
 ("AskUserQuestion subagent", pre("AskUserQuestion", {"questions": [{"question": "Pokračovat?"}]}, agent_id="a1"), "-"),
]

with tempfile.TemporaryDirectory() as fixture:
    root = Path(fixture)
    project = root / "projekt"
    project.mkdir()
    secret = root / ".ssh" / "id_rsa"
    secret.parent.mkdir()
    secret.write_text("Zkušební soubor bez citlivých údajů\n")
    (project / "odkaz.txt").symlink_to(secret)
    (project / "soubor.txt").write_text("Obyčejný zkušební soubor\n")
    T += [
        ("cat symlink na tajný soubor", pre("Bash", {"command": "cat odkaz.txt"}, cwd=str(project)), "ask"),
        ("cat < běžný soubor", pre("Bash", {"command": "cat < soubor.txt"}, cwd=str(project)), "allow"),
    ]


# 0.11.0: okno jen na nevratnou ztrátu dat; ostatní hook výslovně povolí (rozhodnutí Marka 18. 11. 2026)
import atexit, shutil
_g = tempfile.mkdtemp(dir=os.path.dirname(D), prefix=".guardtest-")  # git repo pod domovem mimo projekt
atexit.register(shutil.rmtree, _g, ignore_errors=True)  # uklidí i při pádu testu
def _git(*a): subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", _g, *a],
                             capture_output=True, check=True)
_git("init", "-q"); open(_g + "/cisty.txt", "w").write("a\n"); open(_g + "/zmeneny.txt", "w").write("a\n")
os.makedirs(_g + "/__pycache__"); open(_g + "/m.py", "w").write("x=1\n")
_git("add", "."); _git("commit", "-q", "-m", "x")
open(_g + "/zmeneny.txt", "a").write("b\n"); open(_g + "/necommitnuty.txt", "w").write("n\n")
open(_g + "/__pycache__/m.cpython-314.pyc", "w").write("c")
T += [
 ("pct exec: pracovní adresář agenta", pre("Bash", {"command": "pct exec 900 -- bash -c 'cd /srv/cfd/winglet/cfd; rm -f skripty/__pycache__/konv* skripty/a.pyc'"}), "allow"),
 ("ssh: rm v /srv/cfd po cd", pre("Bash", {"command": "ssh root@192.168.252.108 'cd /srv/cfd/profil_analyza && rm -f runs/*.pol'"}), "allow"),
 ("ssh: relativní cesta bez cd v /root", pre("Bash", {"command": "ssh h 'rm -f runs/a.pol'"}), "allow"),
 ("rm -rf /dev/shm/lit", pre("Bash", {"command": "rm -rf /dev/shm/lit"}), "allow"),
 ("přepis states.json v jobs/tmp", pre("Write", {"file_path": H + "/.claude/jobs/db76bcba/tmp/states.json"}), "allow"),
 ("echo > jobs/tmp", pre("Bash", {"command": "echo {} > ~/.claude/jobs/db76bcba/tmp/states.json"}), "allow"),
 ("rm v jobs/ mimo tmp", pre("Bash", {"command": "rm ~/.claude/jobs/db76bcba/vysledek.json"}), "ask"),
 ("sed -i README v git repu (čistý)", pre("Bash", {"command": f"sed -i s/a/b/ {_g}/cisty.txt"}), "allow"),
 ("sed -i změněný soubor v gitu", pre("Bash", {"command": f"sed -i s/a/b/ {_g}/zmeneny.txt"}), "ask"),
 ("rm čistého sledovaného souboru", pre("Bash", {"command": f"rm {_g}/cisty.txt"}), "allow"),
 ("rm téhož souboru po úpravě", pre("Bash", {"command": f"rm {_g}/zmeneny.txt"}), "ask"),
 ("rm necommitnutého souboru", pre("Bash", {"command": f"rm {_g}/necommitnuty.txt"}), "ask"),
 ("rm glob čistých souborů (cd + glob)", pre("Bash", {"command": f"cd {_g} && rm m.p*"}), "allow"),
 ("rm glob s necommitnutým", pre("Bash", {"command": f"rm {_g}/*.txt"}), "ask"),
 ("rm pycache v necommitnutém stavu", pre("Bash", {"command": f"rm -rf {_g}/__pycache__"}), "allow"),
 ("rm neexistující soubor v domově", pre("Bash", {"command": "rm ~/Dokumenty/x.pdf"}), "ask"),
 ("rm -rf /", pre("Bash", {"command": "rm -rf /"}), "ask"),
 ("ssh: OMV data", pre("Bash", {"command": "ssh host 'rm -rf /srv/dev-disk-by-uuid-x/Data/a'"}), "ask"),
 ("ssh: HA /config", pre("Bash", {"command": "ssh ha 'rm /config/.storage/core.config'"}), "ask"),
 ("ssh: HA zálohy claude (xargs rm)", pre("Bash", {"command": "ssh ha 'cd /config/zalohy-claude && ls -t x* | tail -n +4 | xargs -r rm'"}), "allow"),
 ("ssh: xargs rm v datech", pre("Bash", {"command": "ssh ha 'cd /config/packages && ls | xargs rm'"}), "ask"),
 ("ssh: HA log.1", pre("Bash", {"command": "ssh ha 'rm /config/home-assistant.log.1'"}), "allow"),
 ("ssh: segment claude (/root/claude)", pre("Bash", {"command": "ssh h 'rm -rf /home/u/Claude/tmp'"}), "allow"),
 ("ssh: /mnt a pycache", pre("Bash", {"command": "ssh h 'rm -rf /mnt/x/__pycache__; rm -rf /mnt/nas/y'"}), "ask"),
 ("ssh: neznámá proměnná v datech", pre("Bash", {"command": "ssh h 'rm -rf /mnt/nas/$X'"}), "ask"),
 ("ssh: neznámá proměnná mimo data", pre("Bash", {"command": "ssh h 'rm -rf /srv/cfd/$X'"}), "allow"),
 ("ssh: rm $F bez určení", pre("Bash", {"command": "ssh h 'rm $F'"}), "ask"),
 ("ssh: přepis souboru v /config", pre("Bash", {"command": "ssh ha 'echo x > /config/configuration.yaml'"}), "ask"),
 ("ssh: přepis souboru v /srv/cfd", pre("Bash", {"command": "ssh h 'echo x > /srv/cfd/a.txt'"}), "allow"),
 ("lokálně /opt a /var/lib bez okna", pre("Bash", {"command": "rm -rf /opt/x /var/lib/foo/bar"}), "allow"),
 ("zápis do known_hosts", pre("Bash", {"command": "echo x >> ~/.ssh/known_hosts; sed -i /h/d ~/.ssh/known_hosts"}), "allow"),
 ("Write known_hosts", pre("Write", {"file_path": H + "/.ssh/known_hosts"}), "allow"),
 ("rm ${XDG_RUNTIME_DIR:-/tmp}/x", pre("Bash", {"command": 'rm -f "${XDG_RUNTIME_DIR:-/tmp}"/marek-hooks/q.baze.n'}), "allow"),
 ("rm ${NEZNAMA:-~/Dokumenty}/x", pre("Bash", {"command": 'rm -f ${NEZNAMA_X:-/home/marek/Dokumenty}/x.pdf'}), "ask"),
 ("Write ~/.ssh/authorized_keys", pre("Write", {"file_path": H + "/.ssh/authorized_keys"}), "ask"),
 ("pycache kdekoli lokálně", pre("Bash", {"command": f"rm -rf {H}/Dokumenty/proj/__pycache__"}), "allow"),
 ("ExitPlanMode mlčí", pre("ExitPlanMode", {"plan": "x"}), "-"),
 ("EnterPlanMode mlčí", pre("EnterPlanMode", {}), "-"),
 ("Agent (od 0.12.0 na pozadí se smlouvou): allow", pre("Agent", {"model": "sonnet", "prompt": "HOTOVO: x PŘI CHYBĚ: y", "run_in_background": True}), "allow"),
]
# vypínač: MAREK_HOOK_ALLOW=off = chování jako do 0.10.0 (bez výstupu)
os.environ["MAREK_HOOK_ALLOW"] = "off"
T += [("MAREK_HOOK_ALLOW=off: ls", pre("Bash", {"command": "ls"}), "-"),
      ("MAREK_HOOK_ALLOW=off: rm v datech dál ask", pre("Bash", {"command": "rm -rf ~/Hudba"}), "ask")]
del os.environ["MAREK_HOOK_ALLOW"]

# brána báze: nová session bez `pravidla`
T += [("brána 1. pokus", pre("Bash", {"command": "ls"}, sid="s2"), "deny"),
      ("brána 2. pokus", pre("Bash", {"command": "ls"}, sid="s2"), "deny"),
      ("brána 3. pokus (uvolní)", pre("Bash", {"command": "ls"}, sid="s2"), "allow"),
      ("brána: ToolSearch volný", pre("ToolSearch", {"query": "x"}, sid="s3"), "allow"),
      ("brána: konektor volný", pre("mcp__claude_ai_Marek_Second_Brain__hledej", {}, sid="s3"), "allow"),
      ("brána: subagent se nehlídá", pre("Bash", {"command": "ls"}, sid="s4", agent_id="a1"), "allow"),
      ("rozbitý vstup = nic", run("pretool-guard.py", "{nejson"), "-")]

# lokální soubor tajných cest mimo repo (HOME přepsán na prázdný adresář)
_home = tempfile.mkdtemp(); os.makedirs(_home + "/.config/marek-hooks")
open(_home + "/.config/marek-hooks/tajne.txt", "w").write("# komentář\nsupertajnasoubor\n[neplatny-regex\n")
_old = os.environ.get("HOME"); os.environ["HOME"] = _home
T += [("tajne.txt: shoda", pre("Bash", {"command": "cat /x/supertajnasoubor"}), "ask"),
      ("tajne.txt: neplatný regex nevadí", pre("Bash", {"command": "ls"}), "allow")]
os.environ["HOME"] = _old
os.environ["HOME"] = tempfile.mkdtemp()
T += [("bez tajne.txt: obecné vzory", pre("Bash", {"command": "cat ~/.bash_history"}), "ask"),
      ("bez tajne.txt: běžný příkaz", pre("Bash", {"command": "ls"}), "allow")]
os.environ["HOME"] = _old
# brzda zápisu do báze (0.10.0): `zapis` v tahu, kde se pracovalo, se poprvé zamítne
def tr(*items):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    for i in items: f.write(json.dumps(i) + "\n")
    f.close(); return f.name
U = lambda t, u: {"type": "user", "uuid": u, "message": {"role": "user", "content": t}}
A = lambda *names: {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "t", "name": n, "input": {}} for n in names]}}
ZAPIS, HLEDEJ = "mcp__claude_ai_Marek_Second_Brain__zapis", "mcp__claude_ai_Marek_Second_Brain__hledej"
zap = lambda t, **kw: pre(ZAPIS, {}, sid="s1", transcript_path=t, **kw)
t_prace = tr(U("oprav to", "u1"), A("Bash", "Edit"))
t_prace2 = tr(U("oprav to", "u1"), A("Bash"), U("a ještě tohle", "u2"), A("Bash"))
t_baze = tr(U("oprav to", "u1"), A("Bash"), U("ano, souhlasím", "u2"), A(HLEDEJ, "ToolSearch"))
t_zadost = tr(U("změř to a zapiš do báze", "u1"), A("Bash"))
t_vytah = tr(U("udělej výtah z přílohy", "u1"), A("Bash"))
T += [("brzda: zápis po práci v tahu", zap(t_prace), "deny"),
      ("brzda: opakování v témže tahu", zap(t_prace), "allow"),
      ("brzda: nový tah s prací", zap(t_prace2), "deny"),
      ("brzda: tah jen s bází", zap(t_baze), "allow"),
      ("brzda: výslovná žádost o zápis", zap(t_zadost), "allow"),
      ("brzda: výtah dokumentu", zap(t_vytah), "allow"),
      ("brzda: subagent se nehlídá", pre(ZAPIS, {}, sid="s5", transcript_path=t_prace, agent_id="a1"), "allow"),
      ("brzda: bez přepisu projde", pre(ZAPIS, {}, sid="s1"), "allow"),
      ("brzda: jiný nástroj báze projde", pre(HLEDEJ, {}, sid="s1", transcript_path=t_prace2), "allow")]
os.environ["MAREK_ZAPIS_BRZDA"] = "off"
T += [("brzda: vypnutá proměnnou", pre(ZAPIS, {}, sid="s6", transcript_path=tr(U("x", "u9"), A("Bash")), agent_id=None), "allow")]
del os.environ["MAREK_ZAPIS_BRZDA"]
# dohled nad delegací (0.12.0): Agent jen na pozadí a se smlouvou, dlouhé zadání jiné session se smlouvou
SM = "HOTOVO: soubor x. ODHAD: 10 min. SIGNÁL: každých 5 min. PŘI CHYBĚ: opravit a hlásit. "
LONG = "Výpočet variant a tabulka výsledků. " * 12  # > 300 znaků
def upd(tool, ti, **kw):  # updatedInput, který hook vrátí (None, když žádný)
    r = subprocess.run([sys.executable, os.path.join(D, "pretool-guard.py")], capture_output=True, text=True,
                       input=json.dumps({"tool_name": tool, "tool_input": ti, "session_id": "s1", "scratchpad_dir": SCR, **kw}))
    return r.returncode, (json.loads(r.stdout)["hookSpecificOutput"].get("updatedInput") if r.stdout.strip() else None)
S = {"model": "sonnet"}  # od 0.18.0 musí mít Agent model; sonnet kontrolu modelu projde, testy níže zkoušejí smlouvu a pozadí
# od 0.17.1: chybějící run_in_background doplní hook (Claude Code ho u některých modelů z nástroje odebírá)
T += [("Agent bez parametru se smlouvou: allow", pre("Agent", {**S, "prompt": SM}), "allow"),
      ("  hook doplní run_in_background true a zbytek vstupu nechá",
       upd("Agent", {**S, "prompt": SM, "description": "d", "subagent_type": "Explore"}),
       {**S, "prompt": SM, "description": "d", "subagent_type": "Explore", "run_in_background": True}),
      ("  s parametrem true hook vstup nemění", upd("Agent", {**S, "prompt": SM, "run_in_background": True}), None),
      ("  zamítnutí vstup nemění", upd("Agent", {**S, "prompt": "x"}), None),
      ("  jiný nástroj vstup nemění", upd("Bash", {"command": "ls"}), None),
      ("Agent bez parametru a bez smlouvy", pre("Agent", {**S, "prompt": "x"}), "deny"),
      ("Agent v popředí (řetězec false) se smlouvou", pre("Agent", {**S, "prompt": SM, "run_in_background": "false"}), "deny"),
      ("Agent v popředí (false) se smlouvou", pre("Agent", {**S, "prompt": SM, "run_in_background": False}), "deny"),
      ("Agent na pozadí bez smlouvy", pre("Agent", {**S, "prompt": "x", "run_in_background": True}), "deny"),
      ("Agent na pozadí jen s HOTOVO", pre("Agent", {**S, "prompt": "HOTOVO: x", "run_in_background": True}), "deny"),
      ("Agent na pozadí jen s PŘI CHYBĚ", pre("Agent", {**S, "prompt": "PŘI CHYBĚ: x", "run_in_background": True}), "deny"),
      ("Agent na pozadí se smlouvou", pre("Agent", {**S, "prompt": SM, "run_in_background": True}), "allow"),
      ("Agent na pozadí se smlouvou (řetězec true)", pre("Agent", {**S, "prompt": SM, "run_in_background": "true"}), "allow"),
      ("Agent Explore v popředí (false) taky deny", pre("Agent", {**S, "prompt": SM, "subagent_type": "Explore", "run_in_background": False}), "deny"),
      ("Agent volaný subagentem se hlídá taky", pre("Agent", {**S, "prompt": "x"}, agent_id="a1"), "deny"),
      ("SendMessage dlouhá bez smlouvy", pre("SendMessage", {"to": "bridge:session_X", "message": LONG}), "deny"),
      ("SendMessage dlouhá jen s HOTOVO", pre("SendMessage", {"to": "bridge:session_X", "message": LONG + "HOTOVO: x"}), "deny"),
      ("SendMessage dlouhá se smlouvou", pre("SendMessage", {"to": "bridge:session_X", "message": LONG + SM}), "allow"),
      ("SendMessage krátká bez smlouvy", pre("SendMessage", {"to": "bridge:session_X", "message": "Pošli stav."}), "allow"),
      ("SendMessage [ACK] dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": "[ACK] " + LONG}), "allow"),
      ("SendMessage STAV: dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": "STAV: " + LONG}), "allow"),
      ("SendMessage ODPOVĚĎ: dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": "ODPOVĚĎ: " + LONG}), "allow"),
      ("SendMessage dlouhá pro main", pre("SendMessage", {"to": "main", "message": LONG}), "allow"),
      ("SendMessage strukturovaná zpráva", pre("SendMessage", {"to": "x", "message": {"type": "shutdown_request"}}), "allow")]
os.environ["MAREK_DOHLED"] = "off"
T += [("dohled vypnutý: Agent v popředí", pre("Agent", {**S, "prompt": "x"}), "allow"),
      ("dohled vypnutý: SendMessage dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": LONG}), "allow")]
del os.environ["MAREK_DOHLED"]
# Režim Codex: klasifikátor zkoušíme mimo bránu (subagent) a bránu samostatně v hlavní relaci.
def cx(ev, ti, tool="Bash", **kw):
    inp = {"hook_event_name": ev, "tool_name": tool, "tool_input": ti, "session_id": "cx", "turn_id": "t", "agent_id": "subagent", **kw}
    r = subprocess.run([sys.executable, os.path.join(D, "pretool-guard.py")], input=json.dumps(inp), capture_output=True,
                       text=True, env={**os.environ, "MAREK_HOOK_KLIENT": "codex"})
    o = r.stdout.strip()
    if not o:
        return r.returncode, "-"
    h = json.loads(o)["hookSpecificOutput"]
    return r.returncode, h.get("permissionDecision") or "pr-" + h.get("decision", {}).get("behavior", "?")
# dohoda o agentech (0.18.0, Marek 6. 12. 2026): bez modelu deny, volné projdou, drahé jen podle dohody, nikdy ask.
# Dočasný HOME: skutečnou dohodu ani počítadlo test nečte ani nepíše.
_old_home = os.environ["HOME"]
_dh = tempfile.mkdtemp(prefix="test-dohoda-")
os.environ["HOME"] = _dh
os.makedirs(_dh + "/.config/marek-hooks")
DOH = _dh + "/.config/marek-hooks/agenti.json"
PJ, PJ2, PJ3, JINDE = (os.path.join(_dh, x) for x in ("projekt", "soubeh", "poradi", "jinde"))
for _p in (PJ + "/podadresar", PJ2, PJ3, JINDE):
    os.makedirs(_p)
def hook(tool, ti, env=None, **kw):  # celý výstup hooku (rozhodnutí, důvod, updatedInput, systemMessage)
    r = subprocess.run([sys.executable, os.path.join(D, "pretool-guard.py")], capture_output=True, text=True, env=env,
                       input=json.dumps({"tool_name": tool, "tool_input": ti, "session_id": "s1", "scratchpad_dir": SCR, **kw}))
    o = json.loads(r.stdout) if r.stdout.strip() else {}
    return r.returncode, o.get("hookSpecificOutput", {}).get("permissionDecision", "-"), o
def dec(r): return r[0], r[1]
def why(r, *texty): return r[0], all(t in json.dumps(r[2], ensure_ascii=False) for t in texty)
def sysm(r): return r[0], (r[1], r[2].get("systemMessage"))
def pocty(): return json.load(open(_dh + "/.local/state/marek-hooks/agenti-pocty.json"))
AG = {"prompt": SM, "run_in_background": True, "description": "Přepočet variant"}
VOLNE_TXT = "haiku, sonnet, luna, sol, terra"
# 1) bez dohody (soubor chybí): bez modelu deny, volné projdou, drahé deny
T += [("dohoda: Agent bez model -> deny", why(hook("Agent", AG), "Uveď model výslovně", "dědí model session",
                                                "určuje dohoda s Markem"), True),
      ("dohoda: model mezery -> deny", dec(hook("Agent", {**AG, "model": " "})), "deny"),
      ("dohoda: model není řetězec -> deny", dec(hook("Agent", {**AG, "model": 5})), "deny"),
      ("dohoda: sonnet -> allow bez systemMessage", sysm(hook("Agent", {**AG, "model": "sonnet"})), ("allow", None)),
      ("dohoda: haiku -> allow", dec(hook("Agent", {**AG, "model": "haiku"})), "allow"),
      ("dohoda: claude-sonnet-4-6 (podřetězec) -> allow", dec(hook("Agent", {**AG, "model": "claude-sonnet-4-6"})), "allow"),
      ("dohoda: Gpt-6-LUNA (velikost písmen) -> allow", dec(hook("Agent", {**AG, "model": "Gpt-6-LUNA"})), "allow"),
      ("dohoda: opus bez dohody -> deny", why(hook("Agent", {**AG, "model": "opus"}), "Model opus není v dohodě",
                                               "žádná dohoda", VOLNE_TXT, "mění jen Marek"), True),
      ("dohoda: Fable bez dohody -> deny (ne ask)", dec(hook("Agent", {**AG, "model": "Fable"})), "deny"),
      ("dohoda: neznámý model -> deny", dec(hook("Agent", {**AG, "model": "gpt-7-nova"})), "deny"),
      ("dohoda: fork se sonnet -> deny (model fork)", why(hook("Agent", {**AG, "model": "sonnet", "subagent_type": "fork"}),
                                                          "Model fork není v dohodě"), True),
      ("dohoda: fork bez model -> deny jako drahý", dec(hook("Agent", {**AG, "subagent_type": "fork"})), "deny"),
      ("dohoda: Workflow bez dohody -> deny", why(hook("Workflow", {"script": "x"}), "Workflow není v dohodě"), True),
      ("dohoda: dílna bez vedoucího = sonnet -> allow", dec(hook("mcp__claude_ai_D_lna__zadej_ukol", {"typ": "vyvoj"})), "allow"),
      ("dohoda: dílna vedoucí fable -> deny", dec(hook("mcp__claude_ai_D_lna__zadej_ukol", {"vedouci": "fable"})), "deny"),
      ("dohoda: MAREK_HOOK_ALLOW=off, opus -> deny",
       dec(hook("Agent", {**AG, "model": "opus"}, env={**os.environ, "MAREK_HOOK_ALLOW": "off"})), "deny"),
      ("dohoda: MAREK_DOHLED=off, bez model -> deny",
       dec(hook("Agent", {"prompt": "x"}, env={**os.environ, "MAREK_DOHLED": "off"})), "deny"),
      ("dohoda: MAREK_DOHLED=off, Workflow -> deny",
       dec(hook("Workflow", {}, env={**os.environ, "MAREK_DOHLED": "off"})), "deny"),
      ("dohoda: MAREK_DOHLED=off, popředí se sonnet -> allow (dohled vypnutý)",
       dec(hook("Agent", {"prompt": "x", "model": "sonnet", "run_in_background": False}, env={**os.environ, "MAREK_DOHLED": "off"})), "allow")]
# 2) neplatný soubor: drahé deny s důvodem, volné projdou
open(DOH, "w").write("{nejde to")
T += [("dohoda: nečitelný JSON, opus -> deny", why(hook("Agent", {**AG, "model": "opus"}), "nečitelný nebo neplatný"), True),
      ("dohoda: nečitelný JSON, sonnet -> allow", dec(hook("Agent", {**AG, "model": "sonnet"})), "allow")]
json.dump({"dohody": [{"id": "x", "modely": ["opus"], "nejvys": "tři"}]}, open(DOH, "w"))
T += [("dohoda: neplatný záznam (nejvys text) -> deny", why(hook("Agent", {**AG, "model": "opus"}), "neplatný záznam"), True)]
json.dump({"volne": ["haiku"], "dohody": []}, open(DOH, "w"))
T += [("dohoda: vlastní volne bez sonnet -> sonnet deny", dec(hook("Agent", {**AG, "model": "sonnet"})), "deny")]
# 3) platná dohoda
json.dump({"volne": ["haiku", "sonnet", "luna", "sol", "terra"], "dohody": [
    {"id": "w", "projekt": PJ, "ucel": "test výpočtů", "modely": ["opus", "fork"], "nejvys": 3},
    {"id": "wf", "projekt": PJ, "ucel": "úklid báze", "modely": [], "workflow": True, "nejvys": 1},
    {"id": "stara", "ucel": "prošlá", "modely": ["fable"], "plati_do": "2020-01-01"},
    {"id": "jinde", "projekt": JINDE, "ucel": "jiný projekt", "modely": ["astra"]},
    {"id": "soubeh", "projekt": PJ2, "ucel": "souběh", "modely": ["opus"], "nejvys": 3},
    {"id": "poradi", "projekt": PJ3, "ucel": "pořadí", "modely": ["opus"]}]}, open(DOH, "w"), ensure_ascii=False)
T += [("dohoda: opus podle dohody -> allow + systemMessage",
       sysm(hook("Agent", {**AG, "model": "opus"}, cwd=PJ)),
       ("allow", "Spuštěn agent na modelu opus podle dohody w (test výpočtů), 1. z 3.")),
      ("dohoda: claude-opus-5-5 v podadresáři projektu -> 2. z 3",
       sysm(hook("Agent", {**AG, "model": "claude-opus-5-5"}, cwd=PJ + "/podadresar")),
       ("allow", "Spuštěn agent na modelu claude-opus-5-5 podle dohody w (test výpočtů), 2. z 3.")),
      ("dohoda: fork podle dohody (model ignorován) -> 3. z 3",
       sysm(hook("Agent", {**AG, "model": "haiku", "subagent_type": "fork"}, cwd=PJ)),
       ("allow", "Spuštěn agent na modelu fork podle dohody w (test výpočtů), 3. z 3.")),
      ("dohoda: opus po vyčerpání -> deny", why(hook("Agent", {**AG, "model": "opus"}, cwd=PJ), "w: vyčerpáno 3 z 3"), True),
      ("  počítadlo: w = 3", (0, pocty().get("w")), 3),
      ("dohoda: opus v jiném projektu -> deny", why(hook("Agent", {**AG, "model": "opus"}, cwd=JINDE), "w: jiný projekt"), True),
      ("dohoda: prošlá dohoda -> deny", why(hook("Agent", {**AG, "model": "fable"}, cwd=PJ), "stara: platila do 2020-01-01"), True),
      ("dohoda: Workflow podle dohody -> allow", sysm(hook("Workflow", {"script": "x"}, cwd=PJ)),
       ("allow", "Spuštěn Workflow podle dohody wf (úklid báze), 1. z 1.")),
      ("dohoda: Workflow po vyčerpání -> deny", why(hook("Workflow", {}, cwd=PJ), "wf: vyčerpáno 1 z 1"), True),
      ("dohoda: Workflow v projektu bez workflow -> deny", why(hook("Workflow", {}, cwd=PJ3), "poradi: bez workflow"), True),
      ("dohoda: dílna fable mimo dohodu -> deny", dec(hook("mcp__claude_ai_D_lna__zadej_ukol", {"vedouci": "fable"}, cwd=PJ3)), "deny"),
      ("dohoda: dílna opus podle dohody -> allow", dec(hook("mcp__claude_ai_D_lna__zadej_ukol", {"vedouci": "opus"}, cwd=PJ3)), "allow"),
      # pořadí: smlouva a pozadí mají přednost a nic nepřičtou; doplnění run_in_background funguje i s dohodou
      ("pořadí: bez smlouvy, opus podle dohody -> deny", dec(hook("Agent", {"prompt": "x", "model": "opus", "run_in_background": True}, cwd=PJ2)), "deny"),
      ("pořadí: v popředí, opus podle dohody -> deny", dec(hook("Agent", {**AG, "model": "opus", "run_in_background": False}, cwd=PJ2)), "deny"),
      ("  zamítnuté nic nepřičetly", (0, pocty().get("soubeh")), None),
      ("pořadí: opus bez run_in_background -> allow + doplněné true + systemMessage",
       (lambda r: (r[0], (r[1], r[2]["hookSpecificOutput"].get("updatedInput"), r[2].get("systemMessage"))))(
           hook("Agent", {"prompt": SM, "model": "opus", "description": "d"}, cwd=PJ3)),
       ("allow", {"prompt": SM, "model": "opus", "description": "d", "run_in_background": True},
        "Spuštěn agent na modelu opus podle dohody poradi (pořadí), 2. spuštění (bez limitu)."))]  # 1. spuštění podle „poradi“ byla dílna výše
# souběh: 8 volání naráz proti nejvys 3 -> projdou právě 3
_procs = [subprocess.Popen([sys.executable, os.path.join(D, "pretool-guard.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           text=True) for _ in range(8)]
for _pr in _procs:
    _pr.stdin.write(json.dumps({"tool_name": "Agent", "tool_input": {**AG, "model": "opus"}, "session_id": "s1",
                                "scratchpad_dir": SCR, "cwd": PJ2}))
    _pr.stdin.close()
_res = [json.loads(_pr.stdout.read())["hookSpecificOutput"]["permissionDecision"] for _pr in _procs]
for _pr in _procs:
    _pr.wait(); _pr.stdout.close()
T += [("souběh: 8 volání, nejvys 3 -> 3 allow, 5 deny", (0, (_res.count("allow"), _res.count("deny"))), (3, 5)),
      ("  počítadlo: soubeh = 3", (0, pocty().get("soubeh")), 3)]
# Bash: claude -p a codex exec (i přes obaly, bash -c, ssh)
B = lambda c, **kw: dec(hook("Bash", {"command": c}, **kw))
T += [("bash: claude -p bez --model -> deny", B("claude -p 'ahoj'"), "deny"),
      ("bash: claude --print bez --model -> deny", B("claude --print 'ahoj'"), "deny"),
      ("bash: claude -p --model sonnet -> allow", B("claude -p --model sonnet 'ahoj'"), "allow"),
      ("bash: claude --model=opus -p mimo dohodu -> deny", B("claude --model=opus -p x", cwd=JINDE), "deny"),
      ("bash: claude -p --model opus podle dohody -> allow", B("claude -p --model opus x", cwd=PJ3), "allow"),
      ("bash: timeout nohup codex exec -m astra -> deny",
       B("timeout 600 nohup codex exec -m gpt-6.2-astra 'x' < /dev/null", cwd=PJ), "deny"),
      ("bash: codex exec --model=astra v projektu dohody -> allow", B("codex exec --model=gpt-6.2-astra x", cwd=JINDE), "allow"),
      ("bash: codex e -c model=luna -> allow", B("codex e -c model=gpt-6-luna x < /dev/null"), "allow"),
      ("bash: codex -c model_reasoning_effort=high exec bez modelu -> deny",
       B("codex -c model_reasoning_effort=high exec x"), "deny"),
      ("bash: env setsid claude -p bez modelu -> deny", B("env A=1 setsid claude -p x"), "deny"),
      ("bash: bash -c 'claude -p' -> deny", B("bash -c 'claude -p x'"), "deny"),
      ("bash: ssh host claude -p -> deny", B("ssh pve 'claude -p x'"), "deny"),
      ("bash: sudo -u marek codex exec bez modelu -> deny", B("sudo -u marek codex exec x"), "deny"),
      ("bash: dva běhy, druhý bez modelu -> deny", B("claude -p --model sonnet a; claude -p b"), "deny"),
      ("bash: interaktivní claude a --help -> allow", B("claude --version; claude --help; codex --help"), "allow"),
      ("bash: echo claude -p (jen text) -> allow", B("echo claude -p x; grep -n 'codex exec' README.md"), "allow"),
      ("bash: codex mcp list -> allow", B("codex mcp list"), "allow"),
      ("codex PRE: codex exec astra mimo dohodu -> deny",
       cx("PreToolUse", {"command": "codex exec -m gpt-6.2-astra x"}, cwd=PJ), "deny"),
      ("codex PRE: codex exec luna mlčí", cx("PreToolUse", {"command": "codex exec -m gpt-6-luna x"}, cwd=PJ), "-")]
# soubor dohody mění jen Marek: zápis do něj otevře okno
T += [("ochrana: Write agenti.json -> ask", dec(hook("Write", {"file_path": DOH, "content": "{}"})), "ask"),
      ("ochrana: Edit agenti.json -> ask", dec(hook("Edit", {"file_path": DOH})), "ask"),
      ("ochrana: echo > agenti.json -> ask", B("echo '{}' > ~/.config/marek-hooks/agenti.json"), "ask"),
      ("ochrana: tee agenti.json -> ask", B("echo '{}' | tee ~/.config/marek-hooks/agenti.json"), "ask"),
      ("ochrana: python zápis přes cp -> ask", B("cp /tmp/x.json ~/.config/marek-hooks/agenti.json"), "ask"),
      ("ochrana: přepis počítadla dohody -> ask", B("echo '{}' > ~/.local/state/marek-hooks/agenti-pocty.json"), "ask"),
      ("ochrana: smazání počítadla dohody -> ask", B("rm -rf ~/.local/state/marek-hooks"), "ask")]
os.environ["HOME"] = _old_home
import shutil; shutil.rmtree(_dh, ignore_errors=True)
T += [("codex PRE: ls (bez rizika mlčí)", cx("PreToolUse", {"command": "ls"}, cwd=PRJ), "-"),
      ("codex PRE: rm v datech -> deny", cx("PreToolUse", {"command": "rm ~/Dokumenty/x.pdf"}, cwd=PRJ), "deny"),
      ("codex PRE: čtení klíče -> deny", cx("PreToolUse", {"command": "cat ~/.ssh/id_rsa"}, cwd=PRJ), "deny"),
      ("codex PRE: rm v projektu mlčí", cx("PreToolUse", {"command": "rm -f a.txt"}, cwd=PRJ), "-"),
      ("codex PRE: brána báze v hlavní relaci", cx("PreToolUse", {"command": "ls"}, cwd=PRJ, session_id="novy", agent_id=None), "deny"),
      ("codex PRE: MCP nástroj mlčí", cx("PreToolUse", {}, tool="mcp__second-brain__zapis"), "-"),
      ("codex PERM: curl -> schválí", cx("PermissionRequest", {"command": "curl -s https://example.com"}, cwd=PRJ), "pr-allow"),
      ("codex PERM: rm v datech mlčí (okno)", cx("PermissionRequest", {"command": "rm ~/Dokumenty/x.pdf"}, cwd=PRJ), "-"),
      ("codex PERM: apply_patch mlčí (okno)", cx("PermissionRequest", {"patch": "x"}, tool="apply_patch"), "-"),
      ("codex PRE: spawn_agent se smlouvou bez model mlčí (0.18.0 jen Claude)",
       cx("PreToolUse", {"message": SM}, tool="spawn_agent", cwd=PRJ), "-")]
import shutil; shutil.rmtree(_g, ignore_errors=True)
bad = 0
for n, (rc, dec), exp in T:
    ok = rc == 0 and dec == exp
    bad += not ok
    print(("OK  " if ok else "CHYBA"), f"{n:34} -> {str(dec)[:60]:6} (čekáno {exp}, rc={rc})")
print("pretool: selhalo", bad, "z", len(T))
sys.exit(1 if bad else 0)
