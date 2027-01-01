#!/usr/bin/env python3
"""Test hooků bez spuštění modelu: do skriptů se pošle vzorový JSON a porovná se výsledek.
Výsledek: allow (bez rizika, od 0.11.0), ask, deny, nebo „-“ (hook mlčí: interaktivní nástroje, chyba, vypínač)."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks")
SCR = "/tmp/claude-1000/x/scratchpad"
import atexit, shutil
_tmp = [tempfile.mkdtemp()]  # dočasné adresáře testu, uklidí je atexit (i při pádu)
atexit.register(lambda: [shutil.rmtree(x, ignore_errors=True) for x in _tmp])
os.environ["XDG_RUNTIME_DIR"] = _tmp[0]
os.environ.pop("CLAUDE_PROJECT_DIR", None)  # projekt určuje jen cwd v testu
# Skutečná dohoda (agenti.json) do testů nesahá: hlídač se pro run() zkopíruje a čte dočasnou se známým obsahem.
_kopie = tempfile.mkdtemp(prefix="test-hlidac-"); _tmp.append(_kopie)
shutil.copytree(D, _kopie + "/hooks", ignore=shutil.ignore_patterns("__pycache__"))
json.dump({"volne": ["haiku", "sonnet", "luna"], "dohody": []}, open(_kopie + "/agenti.json", "w"))
with open(_kopie + "/hooks/pretool-guard.py", encoding="utf-8") as _f: _zdroj = _f.read()
assert _zdroj.count('DOHODA = home + "/.config/marek-hooks/agenti.json"') == 1
with open(_kopie + "/hooks/pretool-guard.py", "w", encoding="utf-8") as _f:
    _f.write(_zdroj.replace('DOHODA = home + "/.config/marek-hooks/agenti.json"', f"DOHODA = {_kopie + '/agenti.json'!r}"))
def run(script, inp):
    r = subprocess.run([sys.executable, os.path.join(_kopie, "hooks", script)], input=json.dumps(inp), capture_output=True, text=True)
    o = r.stdout.strip()
    dec = json.loads(o)["hookSpecificOutput"].get("permissionDecision") if o and "permissionDecision" in o else ("block" if '"block"' in o else ("ctx" if o else "-"))
    return r.returncode, dec
def pre(tool, ti, sid="s1", **kw): return run("pretool-guard.py", {"tool_name": tool, "tool_input": ti, "session_id": sid, "scratchpad_dir": SCR, **kw})
# báze si odemknu nejdřív (jinak by brána zamítla vše)
pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid="s1")
H = os.path.expanduser("~")
PRJ = "/home/marek/ai-agents/claude/styblo"
T = [  # (popis, výsledek, očekávané)
 # čtení a běžná práce
 ("ls", pre("Bash", {"command": "ls -la ~"}), "allow"),
 ("grep journal", pre("Bash", {"command": "journalctl -b | grep -i error"}), "allow"),
 ("git status", pre("Bash", {"command": "git status --short"}), "allow"),
 # slepená interpunkce (0.29.0): další příkaz se musí posoudit
 ("rm po ); ", pre("Bash", {"command": "(cd /tmp && ls); rm -rf ~/Dokumenty"}), "ask"),
 ("rm na novém řádku po &&", pre("Bash", {"command": "ls &&\nrm -rf ~/Dokumenty"}), "ask"),
 ("rm po )&&", pre("Bash", {"command": "(ls)&&rm -rf ~/Dokumenty"}), "ask"),
 ("rm po | a novém řádku", pre("Bash", {"command": "ls |\n(cat);rm -rf ~/Dokumenty"}), "ask"),
 ("rm po ;;", pre("Bash", {"command": "case x in x) ls;;\nesac\nrm -rf ~/Dokumenty"}), "ask"),
 ("přesměrování zůstala", pre("Bash", {"command": "ls >/tmp/a 2>&1 &&\ncat <<<x >>/tmp/b; ls &>/tmp/c"}), "allow"),
 ("<(…) a >| beze změny", pre("Bash", {"command": "diff <(ls /tmp) <(ls /var) >| /tmp/x"}), "allow"),
 ("push --no-verify", pre("Bash", {"command": "git push --no-verify origin master"}), "deny"),
 ("push --no-verify --force: zákaz má přednost před oknem", pre("Bash", {"command": "cd ~ && git push --no-verify --force"}), "deny"),
 ("push s jiným hooksPath", pre("Bash", {"command": "git -c core.hooksPath=/dev/null push"}), "deny"),
 ("commit --no-verify", pre("Bash", {"command": "git commit --no-verify -m x"}), "allow"),
 ("git push", pre("Bash", {"command": "git push origin master"}), "allow"),
 ("git commit", pre("Bash", {"command": "git commit -m x"}), "allow"),
 ("claude -p --model sonnet", pre("Bash", {"command": "claude -p --model sonnet 'ahoj'"}), "allow"),
 ("zadej_ukol: dílna zrušená (0.26.0)", pre("mcp__claude_ai_D_lna__zadej_ukol", {}), "deny"),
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
 # 0.19.1: přesměrování do neznámé cesty = deny s návodem (Marek 10. 12.: okna ho ruší), s jiným problémem dál okno
 ("> \"$(basename $f)\" -> deny", pre("Bash", {"command": "for f in a/x.py; do gh api x > \"$(basename $f)\"; done"}, cwd=PRJ), "deny"),
 ("> $X/soubor -> deny", pre("Bash", {"command": "echo a > $NEZNAMA/soubor"}), "deny"),
 ("> neznámá + rm neznámá -> ask", pre("Bash", {"command": "echo a > $NEZNAMA/s; rm -rf $NEZNAMA/x"}), "ask"),
 (">> neznámá připojení -> allow", pre("Bash", {"command": "echo a >> $NEZNAMA/s"}), "allow"),
 ("rm v /tmp", pre("Bash", {"command": "rm -rf /tmp/x"}), "allow"),
 ("rm v projektu mimo git (0.25.0)", pre("Bash", {"command": f"rm -f {PRJ}/a.txt"}, cwd=PRJ), "ask"),
 ("rm relativně v projektu mimo git (0.25.0)", pre("Bash", {"command": "rm -f a.txt"}, cwd=PRJ), "ask"),
 ("cd do projektu a rm mimo git (0.25.0)", pre("Bash", {"command": f"cd {PRJ}/sub && rm -rf dodavka"}, cwd=PRJ), "ask"),
 ("rm, cwd = HOME", pre("Bash", {"command": "rm a.txt"}, cwd=H), "ask"),
 # 0.15.1: proměnná smyčky for (Winglety 20. 11.: okno „mv do cesty s neznámou proměnnou ($f)“)
 ("for f in data/*.csv; mv … $f v projektu", pre("Bash", {"command": "for f in data/*_zatizeni.csv; do b=$(basename $f); scp -q h:/x/$b data/$b.novy && mv data/$b.novy $f; done"}, cwd=PRJ), "allow"),
 ("for f in ~/Dokumenty/*.pdf; rm $f", pre("Bash", {"command": "for f in ~/Dokumenty/*.pdf; do rm $f; done"}, cwd=PRJ), "ask"),
 ("for f in a b (projekt); rm $f mimo git (0.25.0)", pre("Bash", {"command": "for f in a.txt b.txt; do rm $f; done"}, cwd=PRJ), "ask"),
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
 ("sed -i v projektu mimo git (0.25.0)", pre("Bash", {"command": "sed -i s/a/b/ main.py"}, cwd=PRJ), "ask"),
 ("sed -i v datech mimo projekt", pre("Bash", {"command": f"sed -i s/a/b/ {H}/.bashrc"}, cwd=PRJ), "ask"),
 ("echo >> paměť Claude", pre("Bash", {"command": f"echo x >> {H}/.claude/projects/p/memory/MEMORY.md"}), "deny"),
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
import glob, time
for _st in glob.glob(os.path.join(os.path.dirname(D), ".guardtest-*")):  # zbytky násilně ukončených běhů (starší než 1 h)
    if time.time() - os.path.getmtime(_st) > 3600: shutil.rmtree(_st, ignore_errors=True)
# musí být pod domovem: v /tmp strážce mazání povoluje a test by neověřil okno na data v domově
_g = tempfile.mkdtemp(dir=os.path.dirname(D), prefix=".guardtest-")  # git repo pod domovem mimo projekt
atexit.register(shutil.rmtree, _g, ignore_errors=True)  # uklidí i při pádu testu
def _git(*a): subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", _g, *a],
                             capture_output=True, check=True)
_git("init", "-q"); open(_g + "/cisty.txt", "w").write("a\n"); open(_g + "/zmeneny.txt", "w").write("a\n")
os.makedirs(_g + "/__pycache__"); open(_g + "/m.py", "w").write("x=1\n")
os.makedirs(_g + "/cist"); open(_g + "/cist/c1.txt", "w").write("1\n"); open(_g + "/cist/c2.txt", "w").write("2\n")  # čistá podsložka (0.27.1)
os.makedirs(_g + "/smis"); open(_g + "/smis/c1.txt", "w").write("1\n"); open(_g + "/smis/c2.txt", "w").write("2\n")
os.makedirs(_g + "/.agents"); open(_g + "/.agents/hooks.json", "w").write("{}\n")  # chráněný soubor sledovaný v gitu
os.makedirs(_g + "/cist/pod"); open(_g + "/cist/pod/p.txt", "w").write("p\n")
_git("add", "."); _git("commit", "-q", "-m", "x")
open(_g + "/zmeneny.txt", "a").write("b\n"); open(_g + "/necommitnuty.txt", "w").write("n\n")
open(_g + "/__pycache__/m.cpython-314.pyc", "w").write("c")
open(_g + "/smis/novy.txt", "w").write("n\n")  # smis/: sledované čisté c1, c2 + necommitnutý novy
open(_g + "/c1.txt", "w").write("n\n"); open(_g + "/0.txt", "w").write("n\n"); open(_g + "/.env", "w").write("X=1\n")  # necommitnuté (Carbon)
open(_g + "/cist/.skryty", "w").write("n\n"); os.makedirs(_g + "/cist/.skr"); open(_g + "/cist/.skr/p.txt", "w").write("n\n")  # skryté necommitnuté: glob cist/* je nevidí (Astra)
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
 ("for přes víc slov: neexistující v čisté složce (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/a.txt cist/b.txt; do rm $f; done"}), "ask"),
 ("for přes víc slov přes g=$f: neexistující v čisté složce (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/a.txt cist/b.txt; do g=$f; rm $g; done"}), "ask"),
 ("for přes víc slov: čisté sledované – okno, git o vzoru nerozhoduje (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt cist/c2.txt; do rm $f; done"}), "ask"),
 ("for přes víc slov: jeden necommitnutý (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cisty.txt necommitnuty.txt; do rm $f; done"}), "ask"),
 ("rm * po smyčce se posuzuje celé (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do rm $f; done; rm *"}), "ask"),
 ("for: čisté vedle necommitnutého – okno, git o vzoru nerozhoduje (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do rm $f; done"}), "ask"),
 ("for, pak f=jiný a rm $f (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do echo $f; done; f=novy.txt; rm $f"}), "ask"),
 ("f=jiný uvnitř smyčky (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do f=novy.txt; rm $f; done"}), "ask"),
 ("vnořené smyčky s necommitnutým (0.27.1)", pre("Bash", {"command": f"cd {_g} && for d in . cist; do for f in c1.txt c2.txt; do rm $d/$f; done; done"}), "ask"),
 ("vnořené smyčky čisté (obrácené pořadí) – okno, git o vzoru nerozhoduje (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in c1.txt c2.txt; do for d in cist smis; do rm $d/$f; done; done"}), "ask"),
 ("chráněný soubor ve smyčce (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cisty.txt .agents/hooks.json; do rm $f; done"}), "ask"),
 ("for f; (bez in) po smyčce (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do echo $f; done; for f; do rm $f; done"}), "ask"),
 ("while read f po smyčce (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do echo $f; done; printf 'x\\n' | while read f; do rm $f; done"}), "ask"),
 ("${f:-x} ve smyčce (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/a.txt cist/b.txt; do rm ${{f:-x}}; done"}), "ask"),
 ("g=$f ve smyčce je neznámá (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do g=$f; rm $g; done"}), "ask"),
 ("g=$f ve smyčce, necommitnutý (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt necommitnuty.txt; do g=$f; rm $g; done"}), "ask"),
 ("smyčka: čistý + .pyc – okno, git o vzoru nerozhoduje (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cisty.txt __pycache__/m.cpython-314.pyc; do rm $f; done"}), "ask"),
 ("smyčka: čistý + /tmp – okno, git o vzoru nerozhoduje (0.27.1)", pre("Bash", {"command": f"for f in {_g}/cisty.txt /tmp/x; do rm $f; done"}), "ask"),
 ("Astra: vnitřní for g in \"$f\" a skrytý soubor (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt cist/.skryty; do for g in \"$f\"; do rm -f \"$g\"; done; done"}), "ask"),
 ("Astra: cd \"$d\" do skryté složky (0.27.1)", pre("Bash", {"command": f"cd {_g} && for d in cist/pod cist/.skr; do cd \"$d\" && rm -f p.txt && cd ../..; done"}), "ask"),
 ("Astra: f=… před příkazem (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt cist/.skryty; do f=cist/c1.txt rm -f \"$f\"; done"}), "ask"),
 ("Astra: přiřazení v podshellu (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt cist/.skryty; do g=$f; (g=cist/c1.txt) ; rm -f \"$g\"; done"}), "ask"),
 ("Astra: prev=$f za rm $prev (0.27.1)", pre("Bash", {"command": f"cd {_g} && prev=cist/c1.txt; for f in cist/.skryty cist/c2.txt; do rm -f \"$prev\"; prev=$f; done"}), "ask"),
 ("Astra: přiřazení v podmínce (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt cist/.skryty; do false && f=cist/c1.txt; rm -f \"$f\"; done"}), "ask"),
 ("Astra: přiřazení v bash -c (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt cist/.skryty; do bash -c \"f=cist/c1.txt\"; rm -f \"$f\"; done"}), "ask"),
 ("Astra: rm d/* za smyčkou s echo – okno, příkaz se smyčkou git neposuzuje (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist/c1.txt cist/c2.txt; do echo \"$f\"; done; rm -f cist/*"}), "ask"),
 ("Astra: hluboké vnoření po rm necommitnutého (0.27.1)", pre("Bash", {"command": f"cd {_g} && rm -f cist/.skryty; for f in a b; do :; done; " + "pct exec 100 -- " * 1500 + "g=a"}), "ask"),
 ("Carbon 1a: mapfile > necommitnutý (0.27.1)", pre("Bash", {"command": f"cd {_g} && mapfile < /dev/null > necommitnuty.txt"}), "ask"),
 ("Carbon 1b: read > chráněný (0.27.1)", pre("Bash", {"command": f"cd {_g} && read x < /dev/null > .agents/hooks.json"}), "ask"),
 ("Carbon 1c: mapfile < .env (0.27.1)", pre("Bash", {"command": f"cd {_g} && mapfile -t k < .env"}), "ask"),
 ("Carbon 1d: while read -r a $REPLY (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for REPLY in c1.txt c2.txt; do :; done; printf 'novy.txt\\n' | while read -r; do rm $REPLY; done"}), "ask"),
 ("Carbon 2: p=$d/$(…) ve smyčce (0.27.1)", pre("Bash", {"command": f"cd {_g} && for d in __pycache__ .; do p=$d/$(printf necommitnuty.txt); rm -f $p; done"}), "ask"),
 ("Carbon 3a: prázdná hodnota a ${f:-…} (0.27.1)", pre("Bash", {"command": f"cd {_g}/cist && for f in c1.txt \"\"; do rm ${{f:-../necommitnuty.txt}}; done"}), "ask"),
 ("Carbon 3b: ${f:-$x} vnořené (0.27.1)", pre("Bash", {"command": f"cd {_g} && for x in cist/c1.txt cist/c2.txt; do for f in zmeneny.txt necommitnuty.txt; do rm -f ${{f:-$x}}; done; done"}), "ask"),
 ("Carbon 4a: hodnota s mezerou (-f …) (0.27.1)", pre("Bash", {"command": f"cd {_g} && for x in \"-f cist/c1.txt\" \"-f necommitnuty.txt\"; do rm $x; done"}), "ask"),
 ("Carbon 5a: for ((…)) po smyčce (0.27.1)", pre("Bash", {"command": f"cd {_g} && for i in 1 2; do :; done; for ((i=0; i<1; i++)); do rm $i.txt; done"}), "ask"),
 ("Carbon 5b: unset f (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do unset f; rm -f ${{f:-novy.txt}}; done"}), "ask"),
 ("Carbon 5c: f+= (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in cist cist/c1.txt; do f+=/../necommitnuty.txt; rm -f $f; done"}), "ask"),
 ("Carbon 5d: typeset f= (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for f in c1.txt c2.txt; do typeset f=novy.txt; rm -f $f; done"}), "ask"),
 ("Carbon 5e: bash -c s vlastní smyčkou (0.27.1)", pre("Bash", {"command": f"cd {_g} && for f in necommitnuty.txt zmeneny.txt; do bash -c 'for f in cisty.txt m.py; do :; done'; rm $f; done"}), "ask"),
 ("Carbon 6a: cd $d se sčítá (0.27.1)", pre("Bash", {"command": f"cd {_g}/cist/pod && for d in .. ./..; do cd $d && rm c1.txt; done"}), "ask"),
 ("Carbon 6b: rm $prev; prev=$f (0.27.1)", pre("Bash", {"command": f"cd {_g}/smis && for prev in c1.txt c2.txt; do :; done; for f in novy.txt c1.txt; do rm -f $prev; prev=$f; done"}), "ask"),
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
 ("Agent na pozadí: allow", pre("Agent", {"model": "sonnet", "prompt": "HOTOVO: x PŘI CHYBĚ: y", "run_in_background": True}), "allow"),
]
# vypínač: MAREK_HOOK_ALLOW=off = chování jako do 0.10.0 (bez výstupu)
os.environ["MAREK_HOOK_ALLOW"] = "off"
T += [("MAREK_HOOK_ALLOW=off: ls", pre("Bash", {"command": "ls"}), "-"),
      ("MAREK_HOOK_ALLOW=off: rm v datech dál ask", pre("Bash", {"command": "rm -rf ~/Hudba"}), "ask")]
del os.environ["MAREK_HOOK_ALLOW"]

# brána báze: od 0.20.0 u Claude žádné zamítnutí před `pravidla` (u Codexu zůstává, tests/test-codex-parita.py)
T += [("brána: Claude bez `pravidla` nic nezamítne", pre("Bash", {"command": "ls"}, sid="s2"), "allow"),
      ("brána: ToolSearch volný", pre("ToolSearch", {"query": "x"}, sid="s3"), "allow"),
      ("brána: konektor volný", pre("mcp__claude_ai_Marek_Second_Brain__hledej", {}, sid="s3"), "allow"),
      ("brána: subagent se nehlídá", pre("Bash", {"command": "ls"}, sid="s4", agent_id="a1"), "allow"),
      ("rozbitý vstup = nic", run("pretool-guard.py", "{nejson"), "-")]

# lokální soubor tajných cest mimo repo (HOME přepsán na prázdný adresář)
_home = tempfile.mkdtemp(); _tmp.append(_home); os.makedirs(_home + "/.config/marek-hooks")
open(_home + "/.config/marek-hooks/tajne.txt", "w").write("# komentář\nsupertajnasoubor\n[neplatny-regex\n")
_old = os.environ.get("HOME"); os.environ["HOME"] = _home
T += [("tajne.txt: shoda", pre("Bash", {"command": "cat /x/supertajnasoubor"}), "ask"),
      ("tajne.txt: neplatný regex nevadí", pre("Bash", {"command": "ls"}), "allow")]
os.environ["HOME"] = _old
os.environ["HOME"] = tempfile.mkdtemp(); _tmp.append(os.environ["HOME"])
T += [("bez tajne.txt: obecné vzory", pre("Bash", {"command": "cat ~/.bash_history"}), "ask"),
      ("bez tajne.txt: běžný příkaz", pre("Bash", {"command": "ls"}), "allow")]
os.environ["HOME"] = _old
# brzda zápisu do báze (0.10.0): `zapis` v tahu, kde se pracovalo, se poprvé zamítne
def tr(*items):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, dir=_tmp[0])  # uklidí atexit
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
    r = subprocess.run([sys.executable, os.path.join(_kopie, "hooks", "pretool-guard.py")], capture_output=True, text=True,
                       input=json.dumps({"tool_name": tool, "tool_input": ti, "session_id": "s1", "scratchpad_dir": SCR, **kw}))
    return r.returncode, (json.loads(r.stdout)["hookSpecificOutput"].get("updatedInput") if r.stdout.strip() else None)
S = {"model": "sonnet"}  # od 0.18.0 musí mít Agent model; sonnet kontrolu modelu projde, testy níže zkoušejí smlouvu a pozadí
# od 0.17.1: chybějící run_in_background doplní hook (Claude Code ho u některých modelů z nástroje odebírá)
T += [("Agent bez parametru se smlouvou: allow", pre("Agent", {**S, "prompt": SM}), "allow"),
      ("  hook doplní run_in_background true a zbytek vstupu nechá",
       upd("Agent", {**S, "prompt": SM, "description": "d", "subagent_type": "Explore"}),
       {**S, "prompt": SM, "description": "d", "subagent_type": "Explore", "run_in_background": True}),
      ("  s parametrem true hook vstup nemění", upd("Agent", {**S, "prompt": SM, "run_in_background": True}), None),
      ("  zamítnutí vstup nemění", upd("Agent", {**S, "prompt": SM, "run_in_background": False}), None),
      ("  jiný nástroj vstup nemění", upd("Bash", {"command": "ls"}), None),
      ("Agent bez smlouvy (od 0.20.0 se nevyžaduje)", pre("Agent", {**S, "prompt": "x"}), "allow"),
      ("Agent v popředí (řetězec false) se smlouvou", pre("Agent", {**S, "prompt": SM, "run_in_background": "false"}), "deny"),
      ("Agent v popředí (false) se smlouvou", pre("Agent", {**S, "prompt": SM, "run_in_background": False}), "deny"),
      ("Agent na pozadí se smlouvou", pre("Agent", {**S, "prompt": SM, "run_in_background": True}), "allow"),
      ("Agent na pozadí se smlouvou (řetězec true)", pre("Agent", {**S, "prompt": SM, "run_in_background": "true"}), "allow"),
      ("Agent Explore v popředí (false) taky deny", pre("Agent", {**S, "prompt": SM, "subagent_type": "Explore", "run_in_background": False}), "deny"),
      ("Agent volaný subagentem se hlídá taky", pre("Agent", {**S, "prompt": SM, "run_in_background": False}, agent_id="a1"), "deny"),
      ("SendMessage dlouhá bez smlouvy", pre("SendMessage", {"to": "bridge:session_X", "message": LONG}), "deny"),
      ("SendMessage dlouhá jen s HOTOVO", pre("SendMessage", {"to": "bridge:session_X", "message": LONG + "HOTOVO: x"}), "deny"),
      ("SendMessage dlouhá se smlouvou", pre("SendMessage", {"to": "bridge:session_X", "message": LONG + SM}), "allow"),
      ("SendMessage krátká bez smlouvy", pre("SendMessage", {"to": "bridge:session_X", "message": "Pošli stav."}), "allow"),
      ("SendMessage [ACK] dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": "[ACK] " + LONG}), "allow"),
      ("SendMessage STAV: dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": "STAV: " + LONG}), "allow"),
      ("SendMessage ODPOVĚĎ: dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": "ODPOVĚĎ: " + LONG}), "allow"),
      ("SendMessage dlouhá pro main", pre("SendMessage", {"to": "main", "message": LONG}), "allow"),
      ("SendMessage dlouhá vlastnímu subagentovi (kind agent)", pre("SendMessage", {"to": "x", "recipient_kind": "agent", "message": LONG}), "allow"),
      ("SendMessage dlouhá subagentovi podle ID", pre("SendMessage", {"to": "a9214fd35a7550bb3", "message": LONG}), "allow"),
      ("SendMessage strukturovaná zpráva", pre("SendMessage", {"to": "x", "message": {"type": "shutdown_request"}}), "allow")]
os.environ["MAREK_DOHLED"] = "off"
T += [("dohled vypnutý: Agent v popředí", pre("Agent", {**S, "prompt": "x"}), "allow"),
      ("dohled vypnutý: SendMessage dlouhá", pre("SendMessage", {"to": "bridge:session_X", "message": LONG}), "allow")]
del os.environ["MAREK_DOHLED"]
# Režim Codex: klasifikátor zkoušíme mimo bránu (subagent) a bránu samostatně v hlavní relaci.
def cx(ev, ti, tool="Bash", **kw):
    inp = {"hook_event_name": ev, "tool_name": tool, "tool_input": ti, "session_id": "cx", "turn_id": "t", "agent_id": "subagent", **kw}
    r = subprocess.run([sys.executable, os.path.join(_kopie, "hooks", "pretool-guard.py")], input=json.dumps(inp), capture_output=True,
                       text=True, env={**os.environ, "MAREK_HOOK_KLIENT": "codex"})
    o = r.stdout.strip()
    if not o:
        return r.returncode, "-"
    h = json.loads(o)["hookSpecificOutput"]
    return r.returncode, h.get("permissionDecision") or "pr-" + h.get("decision", {}).get("behavior", "?")
# dohoda o agentech (0.18.0, Marek 6. 12. 2026): bez modelu deny, volné projdou, drahé jen podle dohody, nikdy ask.
# Dočasný HOME: skutečnou dohodu ani počítadlo test nečte ani nepíše.
_old_home = os.environ["HOME"]
_dh = tempfile.mkdtemp(prefix="test-dohoda-"); _tmp.append(_dh)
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
# 0) od 0.29.0 bez souboru není volný žádný model (Marek 31. 12. 2026: „bez výjimky“)
T += [(f"bez dohody: {m} -> deny", why(hook("Agent", {**AG, "model": m}), f"Model {m} není v dohodě", "náš model na Chytrolinu",
                                       "zeptej se ho předem"), True) for m in ("haiku", "sonnet", "gpt-6-luna", "gemini-4-neon")]
T += [("bez dohody: Explore haiku -> deny", dec(hook("Agent", {**AG, "model": "haiku", "subagent_type": "Explore"})), "deny"),
      ("bez dohody: opencode run projde", dec(hook("Bash", {"command": "opencode run -m chytrolin2/Chytrolin-2 x"})), "allow")]
json.dump({"volne": VOLNE_TXT.split(", "), "dohody": []}, open(DOH, "w"))
# 1) dohoda s volnými modely: bez modelu deny, volné projdou, ostatní deny
T += [("dohoda: Agent bez model -> deny", why(hook("Agent", AG), "Uveď model výslovně", "dědí model session",
                                                "určuje dohoda s Markem"), True),
      ("dohoda: model mezery -> deny", dec(hook("Agent", {**AG, "model": " "})), "deny"),
      ("dohoda: model není řetězec -> deny", dec(hook("Agent", {**AG, "model": 5})), "deny"),
      ("dohoda: sonnet -> allow bez systemMessage", sysm(hook("Agent", {**AG, "model": "sonnet"})), ("allow", None)),
      ("dohoda: haiku -> allow", dec(hook("Agent", {**AG, "model": "haiku"})), "allow"),
      ("dohoda: claude-sonnet-4-6 (podřetězec) -> allow", dec(hook("Agent", {**AG, "model": "claude-sonnet-4-6"})), "allow"),
      ("dohoda: Gpt-6-LUNA (velikost písmen) -> allow", dec(hook("Agent", {**AG, "model": "Gpt-6-LUNA"})), "allow"),
      ("dohoda: opus bez dohody -> deny", why(hook("Agent", {**AG, "model": "opus"}), "Model opus není v dohodě",
                                               "žádná dohoda", "Bez dohody smíš: " + VOLNE_TXT), True),
      ("dohoda: Fable bez dohody -> deny (ne ask)", dec(hook("Agent", {**AG, "model": "Fable"})), "deny"),
      ("dohoda: neznámý model -> deny", dec(hook("Agent", {**AG, "model": "gpt-7-nova"})), "deny"),
      ("dohoda: fork se sonnet -> deny (model fork)", why(hook("Agent", {**AG, "model": "sonnet", "subagent_type": "fork"}),
                                                          "Model fork není v dohodě"), True),
      ("dohoda: fork bez model -> deny jako drahý", dec(hook("Agent", {**AG, "subagent_type": "fork"})), "deny"),
      ("dohoda: Workflow bez dohody -> deny", why(hook("Workflow", {"script": "x"}), "Workflow není v dohodě"), True),
      ("dílna zrušená: bez vedoucího -> deny (0.26.0)", dec(hook("mcp__claude_ai_D_lna__zadej_ukol", {"typ": "vyvoj"})), "deny"),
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
      ("dohoda: nečitelný JSON, sonnet -> deny", dec(hook("Agent", {**AG, "model": "sonnet"})), "deny")]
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
      ("dílna zrušená: i opus podle dohody -> deny (0.26.0)", dec(hook("mcp__claude_ai_D_lna__zadej_ukol", {"vedouci": "opus"}, cwd=PJ3)), "deny"),
      # pořadí: popředí má přednost a nic nepřičte; doplnění run_in_background funguje i s dohodou
      ("pořadí: v popředí, opus podle dohody -> deny", dec(hook("Agent", {**AG, "model": "opus", "run_in_background": False}, cwd=PJ2)), "deny"),
      ("  zamítnuté nic nepřičetly", (0, pocty().get("soubeh")), None),
      ("pořadí: opus bez run_in_background -> allow + doplněné true + systemMessage",
       (lambda r: (r[0], (r[1], r[2]["hookSpecificOutput"].get("updatedInput"), r[2].get("systemMessage"))))(
           hook("Agent", {"prompt": SM, "model": "opus", "description": "d"}, cwd=PJ3)),
       ("allow", {"prompt": SM, "model": "opus", "description": "d", "run_in_background": True},
        "Spuštěn agent na modelu opus podle dohody poradi (pořadí), 1. spuštění (bez limitu)."))]  # dílna (zrušená) se nepočítá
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
# otisk potvrzené dohody (0.29.0): změna mimo okno = při spuštění okno, zápis nástrojem Edit znění potvrdí
_puvodni = open(DOH).read()
json.dump({"dohody": [{"id": "otisk", "modely": ["opus"], "projekt": PJ3}]}, open(DOH, "w"))
OT = _dh + "/.local/state/marek-hooks/agenti-potvrzeno.sha256"
if os.path.exists(OT): os.remove(OT)
_op = lambda: dec(hook("Agent", {**AG, "model": "opus"}, cwd=PJ3))
T += [("otisk: první spuštění znění přijme", _op(), "allow"), ("otisk: beze změny", _op(), "allow")]
json.dump({"dohody": [{"id": "otisk", "modely": ["opus"], "projekt": PJ3, "nejvys": 99}]}, open(DOH, "w"))
T += [("otisk: změna skriptem -> okno", why(hook("Agent", {**AG, "model": "opus"}, cwd=PJ3), "mimo potvrzovací okno"), True),
      ("otisk: změna skriptem -> ask", _op(), "ask")]
hook("Edit", {"file_path": _dh + "/jiny.json"}, hook_event_name="PostToolUse")
T += [("otisk: jiný soubor nic nepotvrdí", _op(), "ask")]
T += [("otisk: PostToolUse mlčí", dec(hook("Edit", {"file_path": DOH}, hook_event_name="PostToolUse")), "-"), ("otisk: po zápisu přes okno projde", _op(), "allow")]
open(DOH, "w").write(_puvodni); os.remove(OT)
# Bash: claude -p a codex exec (i přes obaly, bash -c, ssh)
B = lambda c, **kw: dec(hook("Bash", {"command": c}, **kw))
T += [("bash: claude --bg bez --model -> deny (0.29.0)", B("claude --bg 'ahoj'"), "deny"),
      ("bash: claude --bg --model opus -> deny", B("cd /tmp && claude --bg --name X --model fable 'ahoj'"), "deny"),
      ("bash: claude agents, stop, attach -> allow", B("claude agents --json; claude stop abc; claude logs abc"), "allow"),
      ("bash: claude -p bez --model -> deny", B("claude -p 'ahoj'"), "deny"),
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
# opravy po křížové kontrole 0.18.0 (A–K): mezery rozboru a falešná zamítnutí
T += [  # A: vnořený shell se sloučenými volbami
      ("A: bash -lc 'claude -p' -> deny", B("bash -lc 'claude -p x'"), "deny"),
      ("A: bash -ec -> deny", B("bash -ec 'claude -p x'"), "deny"),
      ("A: sh -lc -> deny", B("sh -lc 'claude -p x'"), "deny"),
      ("A: bash -c -l '…' -> deny", B("bash -c -l 'claude -p x'"), "deny"),
      ("A: sudo bash -lc -> deny", B("sudo bash -lc 'claude -p x'"), "deny"),
      ("A: bash -lc 'rm -rf /mnt/nas/x' -> ask (celý rozbor)", B("bash -lc 'rm -rf /mnt/nas/x'"), "ask"),
      ("A: bash -o pipefail -c 'ls' -> allow", B("bash -o pipefail -c 'ls'"), "allow"),
      # B: ssh se vzdáleným příkazem bez uvozovek
      ("B: ssh host claude --model opus -p -> deny", B("ssh host claude --model opus -p x"), "deny"),
      ("B: ssh -t host claude --print -> deny", B("ssh -t host claude --print x"), "deny"),
      ("B: ssh -p 22 host claude -p -> deny", B("ssh -p 22 host claude -p x"), "deny"),
      ("B: ssh host nohup claude -p -> deny", B("ssh host nohup claude -p x"), "deny"),
      ("B: ssh host codex exec -m luna -> allow", B("ssh host codex exec -m gpt-6-luna x"), "allow"),
      ("B: ssh host sed -i na /config -> ask", B("ssh pve sed -i s/a/b/ /config/x.yaml"), "ask"),
      # C: timeout s desetinným časem
      ("C: timeout 1.5 claude -p -> deny", B("timeout 1.5 claude -p x"), "deny"),
      ("C: timeout .5 -> deny", B("timeout .5 claude -p x"), "deny"),
      ("C: timeout 2.5m -> deny", B("timeout 2.5m claude -p x"), "deny"),
      # D: stdbuf a flock
      ("D: stdbuf -o L claude -p -> deny", B("stdbuf -o L claude -p x"), "deny"),
      ("D: flock soubor claude -p -> deny", B("flock /tmp/zamek claude -p x"), "deny"),
      ("D: flock -w 5 soubor claude -p -> deny", B("flock -w 5 /tmp/zamek claude -p x"), "deny"),
      ("D: flock soubor -c '…' -> deny", B("flock /tmp/zamek -c 'claude -p x'"), "deny"),
      # E: substituce příkazu
      ("E: R=\"$(claude … opus)\" -> deny", B('R="$(claude -p --model opus x)"'), "deny"),
      ("E: echo \"$(claude … opus)\" -> deny", B('echo "$(claude -p --model opus x)"'), "deny"),
      ("E: echo `claude … opus` -> deny", B("echo `claude -p --model opus x`"), "deny"),
      ("E: claude -p $(cat f) --model sonnet -> allow", B("claude -p $(cat f.txt) --model sonnet"), "allow"),
      ("E: '$(claude -p x)' v apostrofech je text -> allow", B("echo '$(claude -p x)'"), "allow"),
      # F: nápověda a slité zápisy
      ("F: codex exec --help -> allow", B("codex exec --help"), "allow"),
      ("F: codex exec -h -> allow", B("codex exec -h"), "allow"),
      ("F: codex e --help -> allow", B("codex e --help"), "allow"),
      ("F: codex exec --version -> allow", B("codex exec --version"), "allow"),
      ("F: claude -p --help -> allow", B("claude -p --help"), "allow"),
      ("F: claude --help -p -> allow", B("claude --help -p"), "allow"),
      ("F: codex exec -mgpt-6-luna -> allow", B("codex exec -mgpt-6-luna x"), "allow"),
      ("F: codex exec -cmodel=luna -> allow", B("codex exec -cmodel=gpt-6-luna x"), "allow"),
      ("F: codex exec --config=model=luna -> allow", B("codex exec --config=model=gpt-6-luna x"), "allow"),
      ("F: codex exec -mgpt-6.2-astra mimo dohodu -> deny", B("codex exec -mgpt-6.2-astra x", cwd=PJ), "deny"),
      # G: záložní model
      ("G: --fallback-model opus mimo dohodu -> deny", B("claude -p --model sonnet --fallback-model opus x", cwd=JINDE), "deny"),
      ("G: --fallback-model=haiku -> allow", B("claude -p --model sonnet --fallback-model=haiku x"), "allow"),
      # H: selhání zavírá
      ("H: NUL v příkazu s claude -> deny", B("claude -p --model opus 'x\u0000y'"), "deny"),
      ("H: NUL v příkazu bez agenta -> beze změny (bez výstupu)", B("cat '/x\u0000y'"), "-"),
      ("H: Task se seznamem místo vstupu -> deny", dec(hook("Task", ["x"])), "deny"),
      ("H: dílna se seznamem místo vstupu -> deny", dec(hook("mcp__dilna__zadej_ukol", ["x"])), "deny"),
      # I: Task a dílna pod jménem mcp__dilna__
      ("I: Task opus mimo dohodu -> deny", dec(hook("Task", {"prompt": "x", "model": "opus"})), "deny"),
      ("I: Task sonnet bez smlouvy -> allow (smlouvu hlídá jen Agent)", dec(hook("Task", {"prompt": "x", "model": "sonnet"})), "allow"),
      ("I: Task bez modelu -> deny", dec(hook("Task", {"prompt": "x"})), "deny"),
      ("I: mcp__dilna__zadej_ukol fable -> deny", dec(hook("mcp__dilna__zadej_ukol", {"vedouci": "fable"})), "deny"),
      ("I: mcp__dilna__zadej_ukol bez vedoucího -> deny (dílna zrušená)", dec(hook("mcp__dilna__zadej_ukol", {})), "deny"),
      # J: >| a mv předka chráněné cesty
      ("J: >| agenti.json -> ask", B("echo '{}' >| ~/.config/marek-hooks/agenti.json"), "ask"),
      ("J: mv ~/.local/state -> ask", B("mv ~/.local/state /tmp/m"), "ask"),
      ("J: mv ~/.config -> ask", B("mv ~/.config /tmp/c"), "ask"),
      ("J: mv ~/.claude/settings.json -> ask", B("mv ~/.claude /tmp/c2"), "ask"),
      ("J: mv jiné složky ~/.local -> allow", B("mv ~/.local/share/x ~/.local/share/y"), "allow"),
      # K: codex review je neinteraktivní běh (codex review --help: „Run a code review non-interactively“)
      ("K: codex review bez modelu -> deny", B("codex review --uncommitted"), "deny"),
      ("K: codex review -c model=luna -> allow", B("codex review -c model=gpt-6-luna --uncommitted"), "allow"),
      ("K: codex review --help -> allow", B("codex review --help"), "allow"),
      ("úklid mktemp: T=$(mktemp -d); rm -rf $T -> allow", B("T=$(mktemp -d); echo x > $T/a; rm -rf $T"), "allow"),
      ("mktemp se šablonou jinde zůstává neznámý -> ask", B("T=$(mktemp -d -p ~/Dokumenty); rm -rf $T"), "ask")]
_puvodni = open(DOH, encoding="utf-8").read()
open(DOH, "w").write("[" * 100000 + "]" * 100000)  # hluboce vnořený JSON (RecursionError)
T += [("H: hluboce vnořený agenti.json, opus -> deny", why(hook("Agent", {**AG, "model": "opus"}, cwd=PJ), "nečitelný nebo neplatný"), True),
      ("H: hluboce vnořený agenti.json, sonnet -> deny", dec(hook("Agent", {**AG, "model": "sonnet"}, cwd=PJ)), "deny")]
open(DOH, "w", encoding="utf-8").write(_puvodni)
os.environ["HOME"] = _old_home
import shutil; shutil.rmtree(_dh, ignore_errors=True)
T += [("codex PRE: ls (bez rizika mlčí)", cx("PreToolUse", {"command": "ls"}, cwd=PRJ), "-"),
      ("codex PRE: rm v datech -> deny", cx("PreToolUse", {"command": "rm ~/Dokumenty/x.pdf"}, cwd=PRJ), "deny"),
      ("codex PRE: čtení klíče -> deny", cx("PreToolUse", {"command": "cat ~/.ssh/id_rsa"}, cwd=PRJ), "deny"),
      ("codex PRE: rm v projektu mimo git zamítne (0.25.0)", cx("PreToolUse", {"command": "rm -f a.txt"}, cwd=PRJ), "deny"),
      ("codex PRE: brána báze v hlavní relaci", cx("PreToolUse", {"command": "ls"}, cwd=PRJ, session_id="novy", agent_id=None), "deny"),
      ("codex PRE: MCP nástroj mlčí", cx("PreToolUse", {}, tool="mcp__second-brain__zapis"), "-"),
      ("codex PERM: curl -> schválí", cx("PermissionRequest", {"command": "curl -s https://example.com"}, cwd=PRJ), "pr-allow"),
      ("codex PERM: rm v datech mlčí (okno)", cx("PermissionRequest", {"command": "rm ~/Dokumenty/x.pdf"}, cwd=PRJ), "-"),
      ("codex PERM: apply_patch mlčí (okno)", cx("PermissionRequest", {"patch": "x"}, tool="apply_patch"), "-"),
      ("codex PRE: spawn_agent se smlouvou bez model mlčí (0.18.0 jen Claude)",
       cx("PreToolUse", {"message": SM}, tool="spawn_agent", cwd=PRJ), "-")]
# ---------- 0.19.0: obsluha (okno jen když je Marek u práce) a přepis bez ztráty ----------
import time as _time
from datetime import datetime as _dt, timezone as _tz
_od = tempfile.mkdtemp(); _tmp.append(_od)
def _iso(minut): return _dt.fromtimestamp(_time.time() - minut * 60, _tz.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
def _radek(minut, kind="human", **kw):  # řádek přepisu: zpráva uživatele (kind None = bez origin, např. budík)
    r = {"type": "user", "isSidechain": False, "timestamp": _iso(minut), "message": {"role": "user", "content": "zpráva"}, **kw}
    if kind:
        r["origin"] = {"kind": kind}
    return json.dumps(r, ensure_ascii=False)
def _asist(minut): return json.dumps({"type": "assistant", "timestamp": _iso(minut), "message": {"role": "assistant", "content": [{"type": "text", "text": 'cituji "kind":"human" v textu'}]}})
def _prepis(jmeno, *radky):
    c = os.path.join(_od, jmeno + ".jsonl")
    open(c, "w", encoding="utf-8").write("\n".join(radky) + "\n")
    return c
RM = {"command": "rm -rf ~/Hudba"}
def ob(tp, ti=RM, tool="Bash", env=None): return hook(tool, ti, env={**os.environ, **(env or {})}, session_id="s1", transcript_path=tp)
_cerstvy = _prepis("cerstvy", _radek(300), _asist(299), _radek(2), _asist(1))
_stary = _prepis("stary", _radek(300), _radek(30), _asist(1))
_budik = _prepis("budik", _radek(30), _radek(1, kind=None, isMeta=True, scheduledTaskId="x"), _asist(0))
_agent = _prepis("agent", _radek(30), _radek(1, kind="peer"), _radek(1, kind="task-notification"), _asist(0))
_nikdo = _prepis("nikdo", _radek(1, kind=None), _asist(0))
_vedlejsi = _prepis("vedlejsi", _radek(30), _radek(1, isSidechain=True), _asist(0))
_zhusteni = _prepis("zhusteni", _radek(3), _radek(200, kind=None, isCompactSummary=True), _radek(120), _asist(118), _asist(0))
_velky = _prepis("velky", _radek(4), *[json.dumps({"type": "assistant", "timestamp": _iso(3), "message": {"content": "x" * 3_000_000}})] * 3)
_poskozeny = _prepis("poskozeny", _radek(30), '{"type": "user", "origin": {"kind":"human"}, "timestamp": "nesmysl"}', '{"kind":"human" rozbité', _asist(0))
def _klik(minut, source, **kw): return json.dumps({"type": "user", "isSidechain": False, "timestamp": _iso(minut), "permissionDecision": {"decision": "accept", "source": source}, "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]}, **kw})
T += [("obsluha: Markův klik v okně se nepočítá -> deny", dec(ob(_prepis("klik", _radek(30), _klik(2, "user_temporary"), _klik(1, "hook"), _asist(1)))), "deny")]
T += [("obsluha: Marek psal před 2 min -> okno", dec(ob(_cerstvy)), "ask"),
      ("obsluha: Marek psal před 30 min -> deny", dec(ob(_stary)), "deny"),
      ("obsluha: deny nese původní důvod a radu", why(ob(_stary), "není u práce", "starší než 10 min", "mazání", "cp -n", "Pojistku neobcházej"), True),
      ("obsluha: budík před 1 min není Marek -> deny", dec(ob(_budik)), "deny"),
      ("obsluha: zpráva agenta a oznámení úlohy nejsou Marek -> deny", dec(ob(_agent)), "deny"),
      ("obsluha: přepis bez Markovy zprávy -> deny", dec(ob(_nikdo)), "deny"),
      ("obsluha: zpráva ve vedlejším řetězci se nepočítá -> deny", dec(ob(_vedlejsi)), "deny"),
      ("obsluha: čerstvá zpráva před staršími řádky (zhuštění) -> okno", dec(ob(_zhusteni)), "ask"),
      ("obsluha: zpráva před 4 min za 9 MB řádků -> okno", dec(ob(_velky)), "ask"),
      ("obsluha: poškozené řádky nevadí -> deny", dec(ob(_poskozeny)), "deny"),
      ("obsluha: přepis neexistuje -> okno jako dřív", dec(ob(_od + "/neni.jsonl")), "ask"),
      ("obsluha: MAREK_OBSLUHA_MIN=off -> okno", dec(ob(_stary, env={"MAREK_OBSLUHA_MIN": "off"})), "ask"),
      ("obsluha: hranice 60 min, zpráva před 30 -> okno", dec(ob(_stary, env={"MAREK_OBSLUHA_MIN": "60"})), "ask"),
      ("obsluha: hranice 1 min, zpráva před 2 -> deny", dec(ob(_cerstvy, env={"MAREK_OBSLUHA_MIN": "1"})), "deny"),
      ("obsluha: neplatná hranice -> výchozí a poznámka", why(ob(_stary, env={"MAREK_OBSLUHA_MIN": "brzy"}), "je neplatné, platí 10"), True),
      ("obsluha: neplatná hranice, Marek u práce -> okno", dec(ob(_cerstvy, env={"MAREK_OBSLUHA_MIN": "-5"})), "ask"),
      ("obsluha: bezpečný příkaz bez obsluhy -> allow", dec(ob(_stary, {"command": "ls -la"})), "allow"),
      ("obsluha: čtení klíče bez obsluhy -> deny", dec(ob(_stary, {"file_path": H + "/.ssh/id_rsa"}, tool="Read")), "deny"),
      ("obsluha: změna nastavení bez obsluhy -> deny", dec(ob(_stary, {"file_path": H + "/.claude/settings.json"}, tool="Edit")), "deny"),
      ("obsluha: noční cp přes ssh bez obsluhy -> deny", dec(ob(_stary, {"command": "ssh chytrolin 'cp nasazeni/studio.container ~/.config/containers/systemd/studio.container'"})), "deny"),
      ("obsluha: totéž s cp -n -> allow", dec(ob(_stary, {"command": "ssh chytrolin 'cp -n nasazeni/studio.container ~/.config/containers/systemd/studio.container'"})), "allow")]
# režim „odcházím“: příkaz marek-bez-obsluhy zapne zamítání hned, novější Markova zpráva ho zruší
_xdg = os.environ["XDG_RUNTIME_DIR"]
def odch(sid, tp, ti=RM, env=None): return hook("Bash", ti, env={**os.environ, **(env or {})}, session_id=sid, transcript_path=tp)
for _s in ("od1", "od2", "od3", "od/../4"):
    pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid=_s)
_pred = dec(odch("od1", _cerstvy))
_zap = odch("od1", _cerstvy, {"command": "marek-bez-obsluhy", "description": "x"})
_po = odch("od1", _cerstvy)
_jina = dec(odch("od2", _cerstvy))
_navrat = _prepis("navrat", _radek(2), _asist(1))
os.makedirs(os.path.join(_xdg, f"marek-hooks-{os.getuid()}"), exist_ok=True)
open(os.path.join(_xdg, f"marek-hooks-{os.getuid()}", "bez-obsluhy-" + __import__("hashlib").sha256(b"od3").hexdigest()[:32]), "w").write(repr(_time.time() - 600))  # odchod před 10 min
_po_navratu = dec(odch("od3", _navrat))
open(os.path.join(_xdg, f"marek-hooks-{os.getuid()}", "bez-obsluhy-" + __import__("hashlib").sha256(b"od5").hexdigest()[:32]), "w").write(repr(_time.time() - 600))
pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid="od5")
_pred_odchodem = dec(odch("od5", _prepis("navrat3", _radek(30), _radek(12), _radek(11))))
_vyp = dec(odch("od1", _cerstvy, env={"MAREK_OBSLUHA_MIN": "off"}))
_zap4 = odch("od/../4", _cerstvy, {"command": "  marek-bez-obsluhy\n"})
_navic = odch("od2", _cerstvy, {"command": "marek-bez-obsluhy; rm -rf ~/Hudba"})
import hashlib as _hl
_stdir = os.path.join(_xdg, f"marek-hooks-{os.getuid()}")
def _st(sid): return os.path.join(_stdir, "bez-obsluhy-" + _hl.sha256(sid.encode()).hexdigest()[:32])
def _stavy(): return os.path.isfile(_st("od/../4")) and not os.path.exists(os.path.join(_xdg, "od4")) and not os.path.exists(_st("od4"))
pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid="od6")
_off_zap = odch("od6", _cerstvy, {"command": "marek-bez-obsluhy"}, env={"MAREK_OBSLUHA_MIN": "off"})
pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid="")
_bez_id = hook("Bash", {"command": "marek-bez-obsluhy"}, env=dict(os.environ), session_id="", transcript_path=_cerstvy)
_t0 = _time.time() - 120
open(_st("od7"), "w").write(repr(_t0))
pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid="od7")
_r7 = json.loads(_radek(0)); _r7["timestamp"] = _dt.fromtimestamp(_t0, _tz.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
_stejne = dec(odch("od7", _prepis("stejne", json.dumps(_r7), _asist(0))))
_obet = os.path.join(_od, "obet.txt"); open(_obet, "w").write("nedotčeno")
if os.path.lexists(_st("od8")): os.remove(_st("od8"))
os.symlink(_obet, _st("od8"))
pre("mcp__claude_ai_Marek_Second_Brain__pravidla", {}, sid="od8")
_odkaz_zap = odch("od8", _cerstvy, {"command": "marek-bez-obsluhy"})
_velky66 = dec(ob(_prepis("velky66", _radek(1), *[json.dumps({"type": "assistant", "timestamp": _iso(0), "message": {"content": "x" * 3_000_000}})] * 22)))
T += [("odchod: před příkazem okno", _pred, "ask"),
      ("odchod: příkaz projde a nahradí se hlášením", (_zap[0], (_zap[1], _zap[2]["hookSpecificOutput"]["updatedInput"]["command"].startswith("echo 'Režim bez obsluhy zapnut"),
                                                              _zap[2]["hookSpecificOutput"]["updatedInput"].get("description"))), ("allow", True, "x")),
      ("odchod: po příkazu hned deny (zpráva před 2 min)", dec(_po), "deny"),
      ("odchod: důvod zmiňuje ohlášený odchod", why(_po, "ohlásil odchod", "mazání"), True),
      ("odchod: jiná session má dál okno", _jina, "ask"),
      ("odchod: Markova zpráva po odchodu režim ruší", _po_navratu, "ask"),
      ("odchod: MAREK_OBSLUHA_MIN=off -> okno", _vyp, "ask"),
      ("odchod: zprávy před odchodem neruší", _pred_odchodem, "deny"),
      ("odchod: stav jen pod otiskem ID ve své složce", (_zap4[0], (_zap4[1], _stavy())), ("allow", True)),
      ("odchod: při off nepotvrdí zapnutí", (_off_zap[0], ("nezapnut" in _off_zap[2]["hookSpecificOutput"]["updatedInput"]["command"])), True),
      ("odchod: bez ID session nezapne", (_bez_id[0], ("nezná ID" in _bez_id[2]["hookSpecificOutput"]["updatedInput"]["command"])), True),
      ("odchod: zpráva ve stejný čas jako odchod neruší", _stejne, "deny"),
      ("odchod: odkaz místo stavu se nenásleduje", (_odkaz_zap[0], (_odkaz_zap[1], open(_obet).read())), ("allow", "nedotčeno")),
      ("obsluha: čerstvá zpráva před 66 MB výstupu -> okno", _velky66, "ask"),
      ("odchod: příkaz s něčím navíc se nenahrazuje", (_navic[0], (_navic[1], "updatedInput" in _navic[2]["hookSpecificOutput"])), ("ask", False)),
      ("odchod: codex příkaz nezná (mlčí)", cx("PreToolUse", {"command": "marek-bez-obsluhy"}, cwd=PRJ), "-")]
_cil = os.path.join(_g, "cil.txt"); open(_cil, "w").write("data")  # existující nesledovaný soubor v datech (nejde vrátit)
C = lambda c: pre("Bash", {"command": c})
T += [("cp přepíše soubor v datech -> ask", C(f"cp /etc/hostname {_cil}"), "ask"),
      ("cp -n -> allow", C(f"cp -n /etc/hostname {_cil}"), "allow"),
      ("cp -an (shluk) -> allow", C(f"cp -an /etc/hostname {_cil}"), "allow"),
      ("cp --no-clobber -> allow", C(f"cp --no-clobber /etc/hostname {_cil}"), "allow"),
      ("cp --update=none (dlouhá volba) -> ask", C(f"cp --update=none /etc/hostname {_cil}"), "ask"),
      ("cp --backup=numbered (výslovná číslovaná záloha) -> allow", C(f"cp --backup=numbered /etc/hostname {_cil}"), "allow"),
      ("cp -b (VERSION_CONTROL=off zálohu vypne) -> ask", C(f"VERSION_CONTROL=off cp -b /etc/hostname {_cil}"), "ask"),
      ("cp --backup=none -> ask", C(f"cp --backup=none /etc/hostname {_cil}"), "ask"),
      ("cp --backup=off -> ask", C(f"cp --backup=off /etc/hostname {_cil}"), "ask"),
      ("cp -S n (přípona, ne -n) -> ask", C(f"cp -Sn /etc/hostname {_cil}"), "ask"),
      ("cp -- -n (jméno souboru) -> ask", C(f"cp -- -n {_cil}"), "ask"),
      ("cp -t s -n (volba s hodnotou) -> ask", C(f"cp -n -t {_g} /etc/cil.txt"), "ask"),
      ("cp -t bez -n -> ask", C(f"cp -t {_g} /etc/cil.txt"), "ask"),
      ("mv přepíše soubor v datech -> ask", C(f"mv {SCR}/x {_cil}"), "ask"),
      ("mv -n -> allow", C(f"mv -n {SCR}/x {_cil}"), "allow"),
      ("cp --backup=numbered -> allow (stará verze jako .~N~)", C(f"cp --backup=numbered /etc/cil.txt {_cil}"), "allow"),
      ("mv --backup=t -> allow", C(f"mv --backup=t {SCR}/x {_cil}"), "allow"),
      ("install --backup=numbered -> allow", C(f"install -m 644 --backup=numbered /etc/cil.txt {_cil}"), "allow"),
      ("cp -b -> ask (VERSION_CONTROL=off zálohu vypne)", C(f"cp -b /etc/cil.txt {_cil}"), "ask"),
      ("cp -ab --backup=numbered -> ask (-b ve shluku)", C(f"cp -ab --backup=numbered /etc/cil.txt {_cil}"), "ask"),
      ("cp --backup=simple -> ask (přepíše starší zálohu)", C(f"cp --backup=simple /etc/cil.txt {_cil}"), "ask"),
      ("cp --backup=numbered --backup=none -> ask", C(f"cp --backup=numbered --backup=none /etc/cil.txt {_cil}"), "ask"),
      ("ssh: cp --backup=numbered do ~/.config -> allow", C("ssh chytrolin 'cp --backup=numbered a.container ~/.config/containers/systemd/a.container'"), "allow"),
      ("ssh: cp do ~/.config bez zálohy -> ask", C("ssh chytrolin 'cp a.container ~/.config/containers/systemd/a.container'"), "ask"),
      ("mv -n -f (platí poslední) -> ask", C(f"mv -n -f {SCR}/x {_cil}"), "ask"),
      ("mv -nf (platí poslední) -> ask", C(f"mv -nf {SCR}/x {_cil}"), "ask"),
      ("mv -f -n (cokoli mimo seznam) -> ask", C(f"mv -f -n {SCR}/x {_cil}"), "ask"),
      ("install přepíše soubor v datech -> ask", C(f"install -m 644 /etc/hostname {_cil}"), "ask"),
      ("install -b -> ask", C(f"install -b -m 644 /etc/hostname {_cil}"), "ask"),
      ("install -n neexistuje -> ask", C(f"install -n /etc/hostname {_cil}"), "ask"),
      ("install -m 644b… (hodnota, ne -b) -> ask", C(f"install -m644 /etc/hostname {_cil}"), "ask"),
      ("cp -n do klíčů se ptá dál", C("cp -n /etc/hostname ~/.ssh/authorized_keys"), "ask"),
      ("cp -n do nastavení Claude se ptá dál", C("cp -n /etc/hostname ~/.claude/settings.json"), "ask"),
      ("cp -n s neznámou proměnnou -> ask", C("cp -n /etc/hostname ~/$X/soubor"), "ask"),
      ("cp s neznámou proměnnou -> ask", C("cp /etc/hostname ~/$X/soubor"), "ask"),
      ("ssh: cp -n vzdáleně -> allow", C("ssh nas 'cp -n /tmp/a /home/u/b'"), "allow"),
      ("ssh: cp vzdáleně -> ask", C("ssh nas 'cp /tmp/a /home/u/b'"), "ask"),
      ("ssh: mv --backup=numbered vzdáleně -> allow", C("ssh nas 'mv --backup=numbered /tmp/a /home/u/b'"), "allow"),
      ("cp -n -i (pozdější -i ruší -n) -> ask", C(f"cp -n -i /etc/hostname {_cil}"), "ask"),
      ("cp -ni -> ask", C(f"cp -ni /etc/hostname {_cil}"), "ask"),
      ("cp -S -n (hodnota volby) -> ask", C(f"cp -S -n /etc/hostname {_cil}"), "ask"),
      ("cp --update=none --update=all -> ask", C(f"cp --update=none --update=all /etc/hostname {_cil}"), "ask"),
      ("cp -anv -> allow", C(f"cp -anv /etc/hostname {_cil}"), "allow"),
      ("mv -nv -> allow", C(f"mv -nv {SCR}/x {_cil}"), "allow"),
      ("mv -an (-a mv nezná) -> ask", C(f"mv -an {SCR}/x {_cil}"), "ask"),
      ("cp -n -- x cíl -> ask", C(f"cp -n -- /etc/hostname {_cil}"), "ask")]
# paměť Claude Code (0.30.0): zápis jen oknem, strop objemu, příkazem nikdy
_pam = tempfile.mkdtemp(prefix="test-pamet-", dir=H + "/.claude/projects"); _tmp.append(_pam)
M = _pam + "/memory"; os.makedirs(M)
_hl = "---\nname: a\ndescription: b\n---\n\n"
W = lambda f, c, **k: dec(pre("Write", {"file_path": f"{M}/{f}", "content": c}, **k))
E = lambda f, a, b, **k: dec(pre("Edit", {"file_path": f"{M}/{f}", "old_string": a, "new_string": b, **k}))
Path(M, "stara.md").write_text(_hl + "x" * 900); Path(M, "mala.md").write_text(_hl + "ab ab")
T += [("paměť: krátká poznámka -> ask", W("nova.md", _hl + "Jméno se komolí."), "ask"),
      ("paměť: 300 znaků -> ask", W("nova.md", _hl + "x" * 300), "ask"),
      ("paměť: 301 znaků -> deny", W("nova.md", _hl + "x" * 301), "deny"),
      ("paměť: text schovaný v hlavičce -> deny", W("nova.md", "---\ndescription: " + "x" * 700 + "\n---\na"), "deny"),
      ("paměť: seznam 1000 -> ask", W("MEMORY.md", "x" * 1000), "ask"),
      ("paměť: seznam 1001 -> deny", W("MEMORY.md", "x" * 1001), "deny"),
      ("paměť: zkrácení dlouhé -> ask", E("stara.md", "x" * 100, ""), "ask"),
      ("paměť: prodloužení dlouhé -> deny", E("stara.md", "x" * 900, "x" * 901), "deny"),
      ("paměť: Edit přes strop -> deny", E("mala.md", "ab", "x" * 299), "deny"),
      ("paměť: Edit replace_all přes strop -> deny", E("mala.md", "ab", "x" * 160, replace_all=True), "deny"),
      ("paměť: Edit jednou pod stropem -> ask", E("mala.md", "ab", "x" * 160), "ask"),
      ("paměť: Edit zakládá dlouhou -> deny", E("nova.md", "", "x" * 301), "deny"),
      ("paměť: Edit zakládá krátkou -> ask", E("nova.md", "", "x" * 300), "ask"),
      ("paměť: přes .. -> ask", dec(pre("Write", {"file_path": f"{M}/../memory/n.md", "content": "a"})), "ask"),
      ("paměť: vedle ní -> allow", dec(pre("Write", {"file_path": f"{_pam}/memory2/n.md", "content": "a"})), "allow"),
      ("paměť: čtení -> allow", dec(pre("Read", {"file_path": f"{M}/mala.md"})), "allow"),
      ("paměť: cat -> allow", B(f"cat {M}/mala.md"), "allow"),
      ("paměť: cp ven -> allow", B(f"cp {M}/mala.md /tmp/zaloha.md"), "allow"),
      ("paměť: rm -> allow", B(f"rm {M}/mala.md"), "allow"),
      ("paměť: > -> deny", B(f"echo a > {M}/n.md"), "deny"),
      ("paměť: >> -> deny", B(f"echo a >> {M}/MEMORY.md"), "deny"),
      ("paměť: cd a heredoc -> deny", B(f"cd {M} && cat > n.md <<'X'\na\nX"), "deny"),
      ("paměť: tee -a -> deny", B(f"echo a | tee -a {M}/MEMORY.md"), "deny"),
      ("paměť: cp do složky -> deny", B(f"cp /tmp/n.md {M}/"), "deny"),
      ("paměť: cp -t -> deny", B(f"cp -t {M} /tmp/n.md"), "deny"),
      ("paměť: cp -tSLOŽKA -> deny", B(f"cp -t{M} /tmp/n.md"), "deny"),
      ("paměť: mv --target-directory= -> deny", B(f"mv --target-directory={M} /tmp/n.md"), "deny"),
      ("paměť: cp --target-directory= jinam -> allow", B(f"cp --target-directory=/tmp {M}/mala.md"), "allow"),
      ("paměť: mv -> deny", B(f"mv /tmp/n.md {M}/n.md"), "deny"),
      ("paměť: sed -i -> deny", B(f"sed -i s/a/b/ {M}/mala.md"), "deny"),
      ("paměť: ssh na jiný stroj beze změny", B("ssh edge 'echo a >> /home/marek/.claude/projects/x/memory/a.md'"), "allow")]
for _i in range(8): Path(M, f"p{_i}.md").write_text("a")
T += [("paměť: jedenáctá poznámka -> deny", W("nova.md", "a"), "deny"),
      ("paměť: úprava při plném počtu -> ask", W("p1.md", "b"), "ask")]
shutil.rmtree(_g, ignore_errors=True)
bad = 0
for n, (rc, dec), exp in T:
    ok = rc == 0 and dec == exp
    bad += not ok
    print(("OK  " if ok else "CHYBA"), f"{n:34} -> {str(dec)[:60]:6} (čekáno {exp}, rc={rc})")
print("pretool: selhalo", bad, "z", len(T))
sys.exit(1 if bad else 0)
