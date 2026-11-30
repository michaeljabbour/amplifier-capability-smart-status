"""Stdlib tests for the status library and CLI. Run: python3 -m unittest discover -s tests"""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _k in ("CLAUDE_CODE_SESSION_ID", "STATUS_SESSION"):  # tests run as no session
    os.environ.pop(_k, None)
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from amplifier_capability_smart_status import core as S  # noqa: E402

import golden_cases  # noqa: E402

SCRIPT = str(ROOT / "status.py")

SAMPLE = """+++
title = "Warp port"

[due]
every_commits = 2

[[track]]
name = "Plain terminal 0.4.0"
percent = 90
state = "Done; needs tablet test"
evidence = "commit f0d1f70"

[[track]]
name = "Warp: compiles for Android"
percent = "100%"
state = "Done"
evidence = ["CI run 42"]

[[track]]
name = "Warp: on your tablet"
percent = 0
waiting_on_user = "Install the APK"

[[track]]
name = "Warp: IME"
percent = 30
active = true
owner = "agent:kbd"
blocked_by = "upstream bug"
unblocker = "maintainer"
updated_at = 2026-11-01T00:00:00Z
+++

notes
"""

GRID_SAMPLE = """+++
title = "Warp port"
[[track]]
name = "Plain terminal 0.4.0"
percent = 90
state = "Done; needs tablet test"
evidence = ["x"]
[[track]]
name = "Warp: compiles for Android"
percent = 100
state = "Done"
evidence = ["x"]
[[track]]
name = "Warp: runs on emulator"
percent = 75
state = "Live now on your screen"
evidence = ["x"]
[[track]]
name = "Warp: keyboard (Ctrl/Esc, IME)"
percent = 30
state = "Next up"
evidence = ["x"]
[[track]]
name = "Warp: on your tablet"
percent = 0
state = "Waiting on you"
evidence = ["x"]
+++
"""

EXPECTED_GRID = """\
TRACK                              PROGRESS                 STATE
Plain terminal 0.4.0               █████████░  90%          Done; needs tablet test
Warp: compiles for Android         ██████████ 100%          Done
Warp: runs on emulator             ████████░░  75%          Live now on your screen
Warp: keyboard (Ctrl/Esc, IME)     ███░░░░░░░  30%          Next up
Warp: on your tablet               ░░░░░░░░░░   0%          Waiting on you
WARP PORT OVERALL                  ██████░░░░  59%"""

NOW = 1_800_000_000.0


def doc_of(text=SAMPLE):
    return S.parse_status(text)[0]


class ParseTests(unittest.TestCase):
    def test_fields_normalized(self):
        d = doc_of()
        self.assertEqual(d["title"], "Warp port")
        self.assertEqual(len(d["tracks"]), 4)
        t0, t1, t2, t3 = d["tracks"]
        self.assertEqual(t0["evidence"], ["commit f0d1f70"])  # string becomes list
        self.assertEqual(t1["percent"], 100)                   # "100%" accepted
        self.assertEqual(t2["waiting_on_user"], "Install the APK")
        self.assertTrue(t3["active"])
        self.assertEqual(t3["updated_at"], "2026-11-01T00:00:00Z")  # TOML datetime accepted
        self.assertEqual(d["due"]["every_commits"], 2)
        self.assertEqual(d["due"]["every_minutes"], 30)        # defaults merged

    def test_percent_clamped(self):
        d = doc_of('+++\n[[track]]\nname="a"\npercent=150\n[[track]]\nname="b"\npercent=-3\n+++\n')
        self.assertEqual([t["percent"] for t in d["tracks"]], [100, 0])

    def test_missing_front_matter(self):
        with self.assertRaises(S.StatusError):
            S.parse_status("# just markdown\n")

    def test_bad_toml_is_friendly(self):
        with self.assertRaises(S.StatusError) as cm:
            S.parse_status("+++\nname = \n+++\n")
        self.assertIn("not valid TOML", str(cm.exception))

    def test_empty_front_matter(self):
        d, body = S.parse_status("+++\n+++\nhello\n")
        self.assertEqual(d["tracks"], [])
        self.assertEqual(body, "hello\n")

    def test_roundtrip_keeps_data_and_body(self):
        d, body = S.parse_status(SAMPLE)
        d["tracks"][0]["state"] = 'quote " and \\ backslash'
        d["custom"] = "kept"
        d2, body2 = S.parse_status(S.dump_front(d) + body)
        self.assertEqual(d2["tracks"][0]["state"], 'quote " and \\ backslash')
        self.assertEqual(d2["custom"], "kept")
        self.assertEqual([t["name"] for t in d2["tracks"]], [t["name"] for t in d["tracks"]])
        self.assertEqual(d2["due"]["every_commits"], 2)
        self.assertEqual(body2, body)

    def test_newlines_in_values_flattened(self):
        d = doc_of('+++\n[[track]]\nname = "a\\nb"\n+++\n')
        self.assertEqual(d["tracks"][0]["name"], "a b")


class RenderTests(unittest.TestCase):
    def test_bars(self):
        self.assertEqual(S.bar(0), "░" * 10)
        self.assertEqual(S.bar(100), "█" * 10)
        self.assertEqual(S.bar(75), "█" * 8 + "░" * 2)
        self.assertEqual(S.bar(99), "█" * 9 + "░")  # never looks finished early
        for p in range(101):
            self.assertEqual(len(S.bar(p)), 10)

    def test_grid_matches_reference_style(self):
        lines = [l for l in S.render_grid(doc_of(GRID_SAMPLE)).splitlines() if not l.startswith("─")]
        self.assertEqual("\n".join(lines), EXPECTED_GRID)

    def test_alignment_with_estimates_and_long_names(self):
        text = ('+++\n[[track]]\nname = "' + "x" * 80 + '"\npercent = 100\n'
                '[[track]]\nname = "short"\npercent = 0\nstate = "' + "s" * 90 + '"\n+++\n')
        grid = S.render_grid(doc_of(text)).splitlines()
        rows = [l for l in grid if "█" in l or "░" in l]
        bar_cols = {l.index(next(c for c in l if c in "█░")) for l in rows}
        self.assertEqual(len(bar_cols), 1, grid)                 # bars aligned
        self.assertIn("…", rows[0])                             # long name truncated
        self.assertIn("~100%", rows[0])                         # no evidence: estimate
        self.assertIn(" ~0%", rows[1])
        self.assertLessEqual(len(rows[1]), S.NAME_MAX + 2 + 25 + S.STATE_MAX)  # long state truncated
        self.assertTrue(grid[-1].startswith("~ = estimate"))

    def test_sections(self):
        out = S.render_sections(doc_of(), None, None, NOW)
        self.assertIn("RUNNING IN PARALLEL (1)", out)
        self.assertIn("agent:kbd", out)
        self.assertIn("BLOCKED (1)", out)
        self.assertIn("on: upstream bug", out)
        self.assertIn("unblock: maintainer", out)
        self.assertIn("WAITING ON YOU (1)", out)
        self.assertIn("Install the APK", out)
        self.assertIn("(2 tracks have no evidence yet; shown as ~ estimates)", out)
        self.assertNotIn("none (percent is an estimate)", out)
        order = [out.index(h) for h in ("WAITING ON YOU", "BLOCKED", "RUNNING IN PARALLEL", "EVIDENCE")]
        self.assertEqual(order, sorted(order))                  # what needs the user comes first

    def test_one_track_without_evidence_is_singular(self):
        d = doc_of('+++\n[[track]]\nname = "a"\npercent = 5\n+++\n')
        self.assertIn("(1 track has no evidence yet", S.render_sections(d, None, None, NOW))

    def test_gh_reason_is_specific(self):
        cfg = dict(S.DEFAULT_DUE)
        old = os.environ.pop("STATUS_NO_GH", None)
        try:
            self.assertEqual(S.gh_unavailable_reason(dict(cfg, gh=False), {}, None), "disabled in STATUS.md")
            os.environ["STATUS_NO_GH"] = "1"
            self.assertEqual(S.gh_unavailable_reason(cfg, {}, None), "disabled by STATUS_NO_GH")
            del os.environ["STATUS_NO_GH"]
            if S.shutil.which("gh"):
                self.assertEqual(S.gh_unavailable_reason(cfg, {}, None), "no git repo")
                self.assertEqual(S.gh_unavailable_reason(cfg, {}, {"has_remote": False}), "no git remote")
                self.assertEqual(S.gh_unavailable_reason(cfg, {"gh_cache": {"at": 1}}, {"has_remote": True}),
                                 "not signed in or unreachable")
        finally:
            if old is not None:
                os.environ["STATUS_NO_GH"] = old

    def test_empty_doc_renders(self):
        out = S.render_board(doc_of("+++\n+++\n"), None, None, NOW)
        self.assertIn("no tracks yet", out)
        self.assertIn("OVERALL", out)

    def test_stale(self):
        at = S.parse_time("2026-11-03T00:00:00Z")
        assert at is not None
        stale = S.stale_tracks(doc_of(), at)
        self.assertEqual([t["name"] for t, _ in stale], ["Warp: IME"])


class DueTests(unittest.TestCase):
    def setUp(self):
        self.doc = doc_of()
        self.state = {}
        S.mark_reported(self.state, self.doc, {"head": "abc"}, None, NOW)

    def due(self, git=None, gh=None, now=NOW + 60):
        return S.due_reasons(None, self.doc, self.state, git, gh, now)

    def test_first_report_is_due(self):
        self.assertEqual(S.due_reasons(None, self.doc, {}, None, None, NOW), ["no report yet"])

    def test_quiet_right_after_report(self):
        self.assertEqual(self.due(), [])

    def test_time_needs_activity(self):
        self.assertEqual(self.due(now=NOW + 3600), [])           # idle: no nagging
        S.tick(self.state, NOW + 10)
        self.assertIn("60 min since last report", self.due(now=NOW + 3600))

    def test_commits(self):
        self.assertEqual(self.due(git={"commits_since": 1}), [])
        self.assertIn("2 commits since last report", self.due(git={"commits_since": 2}))

    def test_turns_and_tokens(self):
        for _ in range(9):
            S.tick(self.state, NOW)
        self.assertEqual(self.due(), [])
        S.tick(self.state, NOW, tokens=100_000)
        r = self.due()
        self.assertIn("10 turns since last report", r)
        self.assertIn("100,000 tokens since last report", r)

    def test_new_blocker_and_waiting(self):
        self.doc["tracks"][0]["waiting_on_user"] = "Approve the release: now"
        r = self.due()
        self.assertEqual(r, ["newly blocked or waiting on you: Plain terminal 0.4.0"])
        S.mark_reported(self.state, self.doc, None, None, NOW + 60)
        self.assertEqual(self.due(now=NOW + 120), [])            # surfaced once

    def test_prs_and_ci(self):
        gh0 = {"prs": [{"number": 1, "state": "OPEN"}],
               "runs": [{"databaseId": 7, "status": "completed", "conclusion": "success",
                         "updatedAt": "2020-01-01T00:00:00Z"}]}
        S.mark_reported(self.state, self.doc, None, gh0, NOW)
        self.assertEqual(self.due(gh=gh0), [])
        gh1 = {"prs": [{"number": 1, "state": "MERGED"}, {"number": 2, "state": "OPEN"}],
               "runs": gh0["runs"] + [{"databaseId": 8, "status": "completed", "conclusion": "failure",
                                       "workflowName": "build", "updatedAt": S.iso(NOW + 30)}]}
        r = self.due(gh=gh1)
        self.assertIn("PR #1 merged", r)
        self.assertIn("PR #2 opened", r)
        self.assertIn("CI finished: build (failure)", r)

    def test_no_gh_baseline_means_no_pr_trigger(self):
        gh = {"prs": [{"number": 5, "state": "OPEN"}], "runs": []}
        self.assertEqual(self.due(gh=gh), [])

    def test_triggers_can_be_disabled(self):
        self.doc["due"].update(every_commits=0, every_turns=0)
        for _ in range(50):
            S.tick(self.state, NOW)
        self.assertEqual(self.due(git={"commits_since": 99}), [])

    def test_mark_resets_counters(self):
        S.tick(self.state, NOW, tokens=5)
        S.mark_reported(self.state, self.doc, None, None, NOW)
        self.assertEqual((self.state["turns"], self.state["tokens"]), (0, 0))


def run_cli(args, cwd, env_extra=None, stdin=""):
    env = dict(os.environ, **(env_extra or {}))
    return subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd, capture_output=True,
                          text=True, env=env, input=stdin)


class CliTests(unittest.TestCase):
    """End to end, with PATH emptied so neither git nor gh exists."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.env = {"PATH": str(self.dir / "nobin")}

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, stdin=""):
        return run_cli(list(args), self.dir, self.env, stdin)

    def test_no_git_no_gh_flow(self):
        r = self.cli("init", "--title", "Demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(".status/", (self.dir / ".gitignore").read_text())
        self.assertEqual(self.cli("set", "First track", "--remove").returncode, 0)
        r = self.cli("set", "API", "--percent", "40", "--state", "Building", "--active",
                     "--owner", "agent:a", "--evidence", "commit 1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.cli("set", "Deploy", "--waiting", "Approve prod")
        self.assertEqual(self.cli("due").returncode, 0)          # never reported yet
        r = self.cli("show")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("git: not available", r.stdout)
        self.assertIn("gh: not used", r.stdout)
        self.assertIn("WAITING ON YOU (1)", r.stdout)
        self.assertEqual(self.cli("due").returncode, 1)          # show counted as a report
        data = json.loads(self.cli("json").stdout)
        self.assertEqual(data["overall"]["percent"], 20)
        self.assertEqual(data["waiting_on_user"][0]["track"], "Deploy")
        self.assertIsNone(data["signals"]["git"])
        body = (self.dir / "STATUS.md").read_text()
        self.assertIn("API", body.split(S.BEGIN)[1])             # rendered block refreshed

    def test_missing_status_file(self):
        self.assertEqual(self.cli("due").returncode, 1)
        r = self.cli("show")
        self.assertEqual(r.returncode, 2)
        self.assertIn("status init", r.stderr)

    def test_claude_hook_never_breaks(self):
        self.assertEqual(self.cli("hook", "claude-code", stdin="not json").returncode, 0)
        r = self.cli("hook", "claude-code", stdin=json.dumps({"cwd": str(self.dir)}))
        self.assertEqual((r.returncode, r.stdout), (0, ""))      # no STATUS.md: silent

    def test_claude_hook_outputs(self):
        self.cli("init")
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": str(self.dir)}
        r = self.cli("hook", "claude-code", stdin=json.dumps(payload))
        self.assertIn("[status] A project status report is due", r.stdout)   # plain text context
        self.cli("set", "X", "--blocked-by", "keys")
        payload["hook_event_name"] = "Stop"
        r = self.cli("hook", "claude-code", stdin=json.dumps(payload))
        self.assertIn("BLOCKED (1)", json.loads(r.stdout)["systemMessage"])
        self.assertEqual(self.cli("hook", "claude-code", stdin=json.dumps(payload)).stdout, "")

    def test_json_hook(self):
        self.cli("init")
        r = self.cli("hook", "json", "--event", "turn", "--tokens", "5")
        data = json.loads(r.stdout)
        self.assertTrue(data["due"])
        self.assertIn("TRACK", data["report"])

    def test_install_hooks_prints_before_writing(self):
        self.env["HOME"] = str(self.dir / "emptyhome")  # no global skill: the project gets a copy
        self.cli("init")
        r = self.cli("install-hooks", "--harness", "claude-code")
        self.assertIn("Nothing written", r.stdout)
        self.assertFalse((self.dir / ".claude").exists())
        r = self.cli("install-hooks", "--harness", "claude-code", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        settings = json.loads((self.dir / ".claude" / "settings.local.json").read_text())
        self.assertEqual(set(settings["hooks"]), {"UserPromptSubmit", "Stop"})
        self.assertTrue((self.dir / ".claude" / "skills" / "smart-status" / "SKILL.md").exists())

    def test_install_hooks_skips_project_skill_when_installed_globally(self):
        self.cli("init")
        home = self.dir / "home"
        (home / ".claude" / "skills" / "smart-status").mkdir(parents=True)
        (home / ".claude" / "skills" / "smart-status" / "SKILL.md").write_text("x")
        r = run_cli(["install-hooks", "--harness", "claude-code", "--yes"], self.dir,
                    dict(self.env, HOME=str(home)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.dir / ".claude" / "settings.local.json").exists())
        self.assertFalse((self.dir / ".claude" / "skills").exists())     # no duplicate skill
        self.assertIn("already installed", self.cli("install-hooks", "--harness", "claude-code").stdout)

    def test_set_ergonomics_and_validation(self):
        self.cli("init", "--title", "Demo")
        r = self.cli("set", "API", "-p", "40", "-s", "Building", "-o", "agent:a", "-e", "commit 1")
        self.assertEqual(r.returncode, 0, r.stderr)
        # Invalid --percent errors instead of silently overwriting with 0
        bad = self.cli("set", "API", "--percent", "fifty")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("invalid --percent", bad.stderr)
        # --clear-evidence before --evidence replaces instead of wiping the new value
        r = self.cli("set", "API", "--clear-evidence", "--evidence", "commit 2")
        self.assertEqual(r.returncode, 0, r.stderr)
        # --unblock before --blocked-by replaces blocker cleanly
        self.cli("set", "API", "--blocked-by", "old", "--unblocker", "ops")
        self.cli("set", "API", "--unblock", "--blocked-by", "new")
        # Blank track names and blank --rename are rejected
        self.assertEqual(self.cli("set", "   ").returncode, 2)
        self.assertEqual(self.cli("set", "API", "--rename", "  ").returncode, 2)
        doc, _ = S.load(self.dir)
        api = next(t for t in doc["tracks"] if t["name"] == "API")
        self.assertEqual(api["percent"], 40)
        self.assertEqual(api["evidence"], ["commit 2"])
        self.assertEqual(api["blocked_by"], "new")
        self.assertEqual(api["unblocker"], "")


class GitTests(unittest.TestCase):
    @unittest.skipUnless(S.shutil.which("git"), "git not installed")
    def test_commit_trigger_with_real_git(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"STATUS_NO_GH": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
            g = lambda *a: subprocess.run(["git", *a], cwd=d, capture_output=True, env=dict(os.environ, **env))
            g("init", "-q")
            g("commit", "-q", "--allow-empty", "-m", "0")
            run_cli(["init"], d, env)
            run_cli(["show"], d, env)
            for i in range(3):
                g("commit", "-q", "--allow-empty", "-m", str(i))
            r = run_cli(["due", "-v"], d, env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("3 commits since last report", r.stderr)


class GoldenTests(unittest.TestCase):
    """Output recorded from the original status.py must stay byte-identical."""

    def test_byte_identical_to_golden(self):
        got = golden_cases.cases(S)
        files = sorted(p.stem for p in golden_cases.GOLDEN.glob("*.txt"))
        self.assertEqual(sorted(got), files)
        for name, text in got.items():
            with self.subTest(case=name):
                want = (golden_cases.GOLDEN / f"{name}.txt").read_bytes().decode("utf-8")
                self.assertEqual(text, want)


class PackageTests(unittest.TestCase):
    def test_version_and_entry_points_agree(self):
        import amplifier_capability_smart_status as pkg
        self.assertEqual(pkg.__version__, S.VERSION)
        for cmd in ([sys.executable, SCRIPT, "--version"],
                    [sys.executable, "-m", "amplifier_capability_smart_status", "--version"]):
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT / "src")
            self.assertEqual(r.stdout.strip(), S.VERSION, r.stderr)


class SessionTests(unittest.TestCase):
    """Several terminals in one project: each sees and is nagged about only its own tracks."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.base = {"PATH": str(self.dir / "nobin")}
        run_cli(["init", "--title", "Proj"], self.dir, self.base)
        run_cli(["set", "First track", "--remove"], self.dir, self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def as_(self, sid, *args, stdin=""):
        return run_cli(list(args), self.dir, dict(self.base, STATUS_SESSION=sid), stdin)

    def hook(self, sid, event="UserPromptSubmit"):
        payload = {"hook_event_name": event, "cwd": str(self.dir), "session_id": sid}
        return run_cli(["hook", "claude-code"], self.dir, self.base, json.dumps(payload))

    def test_each_session_sees_only_its_tracks(self):
        self.as_("warp", "set", "Warp build", "-p", "80", "--waiting", "Install the APK")
        self.as_("sparks", "set", "Patch the Sparks", "-p", "30")
        warp = self.as_("warp", "show", "--no-signals").stdout
        self.assertIn("Warp build", warp)
        self.assertNotIn("Patch the Sparks", warp)
        self.assertIn("this session: 1 of 2 tracks", warp)
        self.assertIn("Install the APK", warp)
        full = self.as_("warp", "show", "--all", "--no-signals").stdout
        self.assertIn("Patch the Sparks", full)
        self.assertNotIn("this session", full)
        outside = run_cli(["show", "--no-signals"], self.dir, self.base).stdout
        self.assertIn("Patch the Sparks", outside)                        # no session: whole project

    def test_untouched_session_gets_no_board(self):
        self.as_("warp", "set", "Warp build", "-p", "80")
        r = self.hook("bystander")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertEqual(self.as_("bystander", "due").returncode, 1)
        self.assertIn("Warp build", self.as_("bystander", "show", "--no-signals").stdout)  # asked: shown

    def test_schedules_are_separate(self):
        self.as_("a", "set", "A work", "-p", "10")
        self.as_("b", "set", "B work", "-p", "10")
        r = self.hook("a")                                               # first report for a
        self.assertIn("A work", r.stdout)
        self.assertNotIn("B work", r.stdout)
        self.assertEqual(self.hook("a").stdout, "")                     # a just reported
        self.assertIn("B work", self.hook("b").stdout)                   # b's report not consumed by a

    def test_rename_and_remove_follow_the_claim(self):
        self.as_("a", "set", "Old name", "-p", "10")
        self.as_("a", "set", "Old name", "--rename", "New name")
        self.assertIn("New name", self.as_("a", "show", "--no-signals").stdout)
        self.as_("a", "set", "New name", "--remove")
        self.assertEqual(self.as_("a", "due").returncode, 1)              # no tracks left: silent


class SessionGitTests(unittest.TestCase):
    """Regression: the Stop hook re-showed the board right after the agent showed it,
    because commits were counted from the project's old report, not the session's."""

    @unittest.skipUnless(S.shutil.which("git"), "git not installed")
    def test_no_repeat_board_after_session_reports(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"STATUS_NO_GH": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
            g = lambda *a: subprocess.run(["git", *a], cwd=d, capture_output=True, env=dict(os.environ, **env))
            g("init", "-q")
            g("commit", "-q", "--allow-empty", "-m", "0")
            run_cli(["init"], d, env)
            run_cli(["show"], d, env)                       # a project-level report, then work
            for i in range(3):
                g("commit", "-q", "--allow-empty", "-m", str(i))
            me = dict(env, STATUS_SESSION="s1")
            run_cli(["set", "Work", "-p", "50"], d, me)
            shown = run_cli(["show"], d, me)
            self.assertIn("this session", shown.stdout)
            self.assertNotIn("3 commits since last report", shown.stdout.split("SIGNALS")[1].split("due because")[0])
            stop = json.dumps({"hook_event_name": "Stop", "cwd": d, "session_id": "s1"})
            r = run_cli(["hook", "claude-code"], d, env, stop)
            self.assertEqual(r.stdout, "")                  # just reported: nothing to repeat
            self.assertEqual(run_cli(["due"], d, me).returncode, 1)
            g("commit", "-q", "--allow-empty", "-m", "a")
            g("commit", "-q", "--allow-empty", "-m", "b")
            g("commit", "-q", "--allow-empty", "-m", "c")
            r = run_cli(["hook", "claude-code"], d, env, stop)
            self.assertIn("3 commits since last report", r.stdout)  # new work is still reported


class ClaimTests(SessionTests):
    def test_claim_adopts_existing_tracks(self):
        run_cli(["set", "Made by hand", "-p", "50"], self.dir, self.base)  # no session
        self.assertEqual(self.as_("a", "due").returncode, 1)
        r = self.as_("a", "claim", "--all")
        self.assertIn("this session now has 1 of 1 tracks", r.stdout)
        self.assertIn("Made by hand", self.hook("a").stdout)
        self.assertNotEqual(run_cli(["claim", "--all"], self.dir, self.base).returncode, 0)  # no session


class InstallHooksGitTests(unittest.TestCase):
    @unittest.skipUnless(S.shutil.which("git"), "git not installed")
    def test_personal_settings_are_excluded_locally(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"HOME": str(Path(d) / "home"), "STATUS_NO_GH": "1"}
            subprocess.run(["git", "init", "-q"], cwd=d, check=True)
            run_cli(["init"], d, env)
            r = run_cli(["install-hooks", "--harness", "claude-code", "--yes"], d, env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(".claude/settings.local.json", (Path(d) / ".git" / "info" / "exclude").read_text())
            st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=d,
                                capture_output=True, text=True).stdout
            self.assertNotIn("settings.local.json", st)
            r = run_cli(["install-hooks", "--harness", "claude-code"], d, env)
            self.assertIn("already installed", r.stdout)           # idempotent, no second line


class DocsTests(unittest.TestCase):
    def test_readme_carries_agents_snippet(self):
        self.assertIn(S.AGENTS_SNIPPET, (ROOT / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
