"""Install round trip in a temporary HOME: install, rerun, check, edit, uninstall."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _k in ("CLAUDE_CODE_SESSION_ID", "STATUS_SESSION"):  # tests run as no session
    os.environ.pop(_k, None)
INSTALLER = ROOT / "scripts" / "capability.py"
RECEIPT = ".capability-receipt.json"


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name).resolve()
        (self.home / ".claude").mkdir()  # a fake Claude Code install; nothing else exists
        self.bin = self.home / ".local" / "bin"
        self.env = dict(os.environ, HOME=str(self.home),
                        PATH=str(self.bin) + os.pathsep + os.environ.get("PATH", ""))
        self.target = self.home / ".claude" / "skills" / "smart-status"

    def tearDown(self):
        self.tmp.cleanup()

    def run_installer(self, *args):
        return subprocess.run([sys.executable, str(INSTALLER), *args], capture_output=True,
                              text=True, env=self.env, stdin=subprocess.DEVNULL)

    def test_round_trip(self):
        r = self.run_installer("install")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        for rel in ("SKILL.md", "scripts/status", "scripts/amplifier_capability_smart_status/core.py", RECEIPT):
            self.assertTrue((self.target / rel).is_file(), rel)
        self.assertFalse((self.home / ".agents").exists())  # only detected harnesses
        self.assertIn(f"wrote {self.target / 'SKILL.md'}", r.stdout)
        self.assertTrue(r.stdout.rstrip().splitlines()[-1].startswith("Next: "))
        launcher = self.bin / "status"
        v = subprocess.run([str(launcher), "--version"], capture_output=True, text=True, env=self.env)
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertRegex(v.stdout.strip(), r"^\d+\.\d+\.\d+")

        r = self.run_installer("install")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"unchanged: {self.target}", r.stdout)
        self.assertIn("unchanged: launcher", r.stdout)
        self.assertNotIn("wrote", r.stdout)

        r = self.run_installer("check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("FAIL", r.stdout)

        skill = self.target / "SKILL.md"
        skill.write_text(skill.read_text() + "\nlocal edit\n")
        r = self.run_installer("install")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("edited files: SKILL.md", r.stderr)
        self.assertIn("local edit", skill.read_text())  # nothing overwritten
        self.assertEqual(self.run_installer("check").returncode, 1)
        self.assertNotEqual(self.run_installer("uninstall").returncode, 0)

        r = self.run_installer("uninstall", "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.target.exists())
        self.assertFalse(launcher.exists())
        self.assertFalse((self.home / ".claude" / "skills").exists())  # created by install, tidied on uninstall
        self.assertIn("nothing to uninstall", self.run_installer("uninstall").stdout)

    def test_launcher_pins_a_new_enough_python(self):
        """A python3 < 3.11 first on PATH (macOS /usr/bin/python3) must not break `status`."""
        self.assertEqual(self.run_installer("install").returncode, 0)
        text = (self.bin / "status").read_text()
        self.assertNotIn("exec python3 ", text)
        exe = text.split('exec "', 1)[1].split('"', 1)[0]
        self.assertTrue(Path(exe).is_absolute(), exe)
        old = self.home / "oldbin"
        old.mkdir()
        fake = old / "python3"  # a stand-in for an old interpreter that cannot run status
        fake.write_text("#!/bin/sh\necho 'old python' >&2\nexit 1\n")
        fake.chmod(0o755)
        env = dict(self.env, PATH=os.pathsep.join([str(old), str(self.bin), self.env["PATH"]]))
        with tempfile.TemporaryDirectory() as proj:
            for args in (["init", "--title", "Py"], ["show", "--no-signals", "--no-mark"]):
                r = subprocess.run([str(self.bin / "status"), *args], cwd=proj, capture_output=True,
                                   text=True, env=env)
                self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PY OVERALL", r.stdout)

    def test_migrates_the_old_status_skill_name(self):
        """0.3.0 and earlier installed the skill as `status`, which collides with /status."""
        self.assertEqual(self.run_installer("install").returncode, 0)
        old = self.target.parent / "status"
        self.target.rename(old)                       # what a pre-0.3.1 install looks like
        r = self.run_installer("install")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"removed old {old}", r.stdout)
        self.assertFalse(old.exists())
        self.assertTrue((self.target / "SKILL.md").is_file())
        self.assertIn("unchanged", self.run_installer("install").stdout)  # migration is one-time
        self.target.rename(old)                       # an edited old copy is kept, never deleted
        (old / "SKILL.md").write_text("edited")
        r = self.run_installer("install")
        self.assertIn(f"kept old {old}", r.stdout)
        self.assertTrue((old / "SKILL.md").is_file())

    def test_install_written_under_the_old_project_name_is_still_ours(self):
        """0.3.0 receipts and launcher say amplifier-capability-status; a rerun must migrate them."""
        import json
        self.assertEqual(self.run_installer("install").returncode, 0)
        old = self.target.parent / "status"
        self.target.rename(old)
        receipt = json.loads((old / RECEIPT).read_text())
        receipt["id"] = "amplifier-capability-status"
        (old / RECEIPT).write_text(json.dumps(receipt))
        launcher = self.bin / "status"
        launcher.write_text(launcher.read_text().replace("amplifier-capability-smart-status launcher",
                                                         "amplifier-capability-status launcher"))
        r = self.run_installer("install")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn(f"removed old {old}", r.stdout)
        self.assertIn("updated: launcher", r.stdout)
        self.assertIn("amplifier-capability-smart-status launcher", launcher.read_text())
        r = self.run_installer("uninstall")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(launcher.exists())

    def test_refuses_foreign_destination_and_launcher(self):
        foreign = self.home / "skills" / "smart-status"
        foreign.mkdir(parents=True)
        (foreign / "SKILL.md").write_text("someone else's skill\n")
        r = self.run_installer("install", "--dest", str(self.home / "skills"), "--no-bin")
        self.assertEqual(r.returncode, 1)
        self.assertIn("was not installed by this tool", r.stderr)
        self.assertEqual((foreign / "SKILL.md").read_text(), "someone else's skill\n")

        self.bin.mkdir(parents=True)
        (self.bin / "status").write_text("#!/bin/sh\necho mine\n")
        r = self.run_installer("install")
        self.assertEqual(r.returncode, 1)
        self.assertIn("--bin-name pstatus", r.stderr)
        self.assertFalse(self.target.exists())  # refusal writes nothing at all
        r = self.run_installer("install", "--bin-name", "pstatus")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.bin / "status").read_text(), "#!/bin/sh\necho mine\n")
        self.assertTrue((self.bin / "pstatus").is_file())

    def test_plan_writes_nothing_and_dest_override(self):
        dest = self.home / "elsewhere"
        r = self.run_installer("plan", "--dest", str(dest), "--no-bin")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"would install: {dest / 'smart-status'}", r.stdout)
        self.assertFalse(dest.exists())
        r = self.run_installer("install", "--dest", str(dest), "--no-bin")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((dest / "smart-status" / RECEIPT).is_file())
        self.assertFalse((self.home / ".claude" / "skills").exists())
        self.assertFalse(self.bin.exists())

    def test_fallback_destination_when_no_harness(self):
        (self.home / ".claude").rmdir()
        r = self.run_installer("install", "--no-bin")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.home / ".agents" / "skills" / "smart-status" / "SKILL.md").is_file())

    def test_antigravity_discovery_and_preserves_existing_skills_dir(self):
        (self.home / ".claude").rmdir()
        ag_skills = self.home / ".gemini" / "config" / "skills"
        ag_skills.mkdir(parents=True)
        r = self.run_installer("install", "--no-bin")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((ag_skills / "smart-status" / "SKILL.md").is_file())
        self.assertTrue((self.home / ".gemini" / "skills" / "smart-status" / "SKILL.md").is_file())
        r = self.run_installer("uninstall", "--no-bin")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(ag_skills.is_dir())  # existed before install: kept
        self.assertFalse((self.home / ".gemini" / "skills").exists())  # created by install: tidied

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_one_liner_shell_logic_sh_and_fish(self):
        repo_url = "https://github.com/michaeljabbour/amplifier-capability-smart-status"
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install_doc = (ROOT / "docs" / "INSTALL.md").read_text(encoding="utf-8")
        line = next(l.strip() for l in readme.splitlines()
                    if repo_url in l and "scripts/capability.py install" in l)
        self.assertIn(line, install_doc)

        shells = [("sh", shutil.which("sh"))]
        if shutil.which("fish"):
            shells.append(("fish", shutil.which("fish")))
        for name, exe in shells:
            assert exe is not None
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp).resolve()
                (home / ".claude").mkdir()
                env = dict(os.environ, HOME=str(home),
                           PATH=str(home / ".local" / "bin") + os.pathsep + os.environ.get("PATH", ""))
                cmd = line.replace(repo_url, str(ROOT))
                # Fresh install
                r1 = subprocess.run([exe, "-c", cmd], capture_output=True, text=True, env=env,
                                    stdin=subprocess.DEVNULL)
                self.assertEqual(r1.returncode, 0, f"{name} fresh: {r1.stderr}\n{r1.stdout}")
                self.assertIn("installed:", r1.stdout)
                # Rerun is idempotent and reports unchanged
                r2 = subprocess.run([exe, "-c", cmd], capture_output=True, text=True, env=env,
                                    stdin=subprocess.DEVNULL)
                self.assertEqual(r2.returncode, 0, f"{name} rerun: {r2.stderr}\n{r2.stdout}")
                self.assertIn("unchanged:", r2.stdout)
                self.assertNotIn("wrote", r2.stdout)
                # Clone failure surfaces stderr and does not run installer
                bad_home = home / "bad"
                bad_home.mkdir()
                bad_cmd = line.replace(repo_url, str(home / "nonexistent-repo"))
                r3 = subprocess.run([exe, "-c", bad_cmd], capture_output=True, text=True,
                                    env=dict(env, HOME=str(bad_home)), stdin=subprocess.DEVNULL)
                self.assertNotEqual(r3.returncode, 0, f"{name} bad clone unexpectedly passed")
                self.assertTrue(r3.stderr.strip(), f"{name} bad clone swallowed stderr")
                self.assertNotIn("installed:", r3.stdout)


if __name__ == "__main__":
    unittest.main()
