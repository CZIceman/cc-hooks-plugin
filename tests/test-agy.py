#!/usr/bin/env python3
"""Strážce pro Antigravity (hooks/agy-guard.py) na syntetických vstupech agy 1.5.30; bez účtu a bez sítě."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"


class AgyGuard(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory(prefix="test-agy-"))
        self.home = Path(tmp)
        (self.home / "data").mkdir()
        (self.home / "data" / "soubor.txt").write_text("x")
        self.env = dict(os.environ, HOME=tmp, XDG_RUNTIME_DIR=tmp, PYTHONDONTWRITEBYTECODE="1")
        self.env.pop("MAREK_HOOK_KLIENT", None)
        self.env.pop("CLAUDE_PROJECT_DIR", None)

    def guard(self, name, **args):
        data = {"hookEventName": "PreToolUse", "conversationId": "c-1", "cwd": str(self.home / "data"),
                "workspacePaths": [str(self.home / "data")], "transcriptPath": "/neexistuje.jsonl",
                "toolCall": {"id": "t1", "name": name, "args": args}}
        r = subprocess.run([sys.executable, HOOKS / "agy-guard.py"], env=self.env, input=json.dumps(data),
                           capture_output=True, text=True, check=True)
        self.assertEqual(r.stderr, "")
        return json.loads(r.stdout) if r.stdout.strip() else None

    def test_bezpecny_prikaz_projde(self):
        self.assertEqual(self.guard("run_command", CommandLine="echo ahoj"), {"decision": "allow"})

    def test_mazani_dat_zamitne_s_radou(self):
        o = self.guard("run_command", CommandLine="rm -rf /mnt/nas/fotky")  # /tmp i projekt jsou vratné
        self.assertEqual(o["decision"], "deny")
        self.assertIn("Marek spustí sám", o["reason"])
        self.assertIn("Riziková akce", o["reason"])

    def test_nastaveni_agy_chranene(self):
        for path in (".gemini/config/hooks.json", ".gemini/AGENTS.md", ".gemini/antigravity-cli/settings.json",
                     ".gemini/config/plugins/marek-cc-hooks/hooks.json"):
            for tool in ("write_file", "edit_file"):
                self.assertEqual(self.guard(tool, Path=str(self.home / path))["decision"], "deny", (tool, path))
        self.assertEqual(self.guard("write_file", Path=str(self.home / "data" / "novy.txt")), {"decision": "allow"})

    def test_tajemstvi(self):
        self.assertEqual(self.guard("read_file", Path=str(self.home / ".ssh" / "id_rsa"))["decision"], "deny")
        self.assertEqual(self.guard("run_command", CommandLine="cat ~/.ssh/id_ed25519")["decision"], "deny")

    def test_spusteni_agy_podle_dohody(self):
        o = self.guard("run_command", CommandLine="agy -p 'ahoj'")
        self.assertEqual(o["decision"], "deny")
        self.assertIn("model", o["reason"])
        dohoda = self.home / ".config" / "marek-hooks"
        dohoda.mkdir(parents=True)
        (dohoda / "agenti.json").write_text(json.dumps({"volne": ["hydrogen", "neon", "sonnet"], "dohody": []}))
        self.assertEqual(self.guard("run_command", CommandLine="agy -p ahoj --model gemini-4-hydrogen-low")["decision"],
                         "allow")
        self.assertEqual(self.guard("run_command", CommandLine="agy --print=ahoj --model=gemini-4-carbon-high")["decision"],
                         "deny")
        self.assertEqual(self.guard("run_command", CommandLine="agy -p x --model claude-opus-5-5-high")["decision"], "deny")
        self.assertEqual(self.guard("run_command", CommandLine="agy --help"), {"decision": "allow"})
        self.assertEqual(self.guard("run_command", CommandLine="agy models"), {"decision": "allow"})

    def test_ostatni_nastroje_bez_nazoru(self):
        self.assertIsNone(self.guard("search_web", query="x"))
        self.assertIsNone(self.guard("call_mcp_tool", ServerName="s", ToolName="t", Arguments={}))

    def test_vadny_vstup_akci_nezastavi(self):
        r = subprocess.run([sys.executable, HOOKS / "agy-guard.py"], env=self.env, input="není json",
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
