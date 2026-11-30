"""History, milestones, time travel and backfill. Run: python3 -m unittest tests.test_history"""

from __future__ import annotations

import json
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
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from amplifier_capability_smart_status import core as S  # noqa: E402
from amplifier_capability_smart_status import history as H  # noqa: E402

import golden_cases  # noqa: E402

SCRIPT = str(ROOT / "status.py")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "STATUS_NO_GH": "1"}


def track(name, p=0, state="", blocked="", waiting="", evidence=()):
    return S.normalize_track({"name": name, "percent": p, "state": state, "blocked_by": blocked,
                              "waiting_on_user": waiting, "evidence": list(evidence)})


class TempProject(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def lines(self):
        p = H.path_for(self.root)
        return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


class RecordTests(TempProject):
    def test_first_record_full_then_only_changes(self):
        H.record_report(self.root, [track("A", 10, "x"), track("B", 0)], 100, "abcdef123")
        H.record_report(self.root, [track("A", 40, "x"), track("B", 0)], 200, "abcdef123")
        first, second = (json.loads(l) for l in self.lines())
        self.assertEqual(first["c"]["A"], {"p": 10, "s": "x", "b": 0, "w": 0, "e": 0})
        self.assertEqual(first["h"], "abcdef1")
        self.assertEqual(second["c"], {"A": {"p": 40}})
        self.assertNotIn("x", second)

    def test_no_duplicate_when_unchanged(self):
        tracks = [track("A", 10)]
        self.assertIsNotNone(H.record_report(self.root, tracks, 100, None))
        self.assertIsNone(H.record_report(self.root, tracks, 200, None))
        self.assertEqual(len(self.lines()), 1)

    def test_removal_and_append_only(self):
        H.record_report(self.root, [track("A"), track("B")], 100, None)
        before = H.path_for(self.root).read_bytes()
        H.record_report(self.root, [track("A")], 200, None)
        after = H.path_for(self.root).read_bytes()
        self.assertTrue(after.startswith(before))           # past lines never rewritten
        self.assertEqual(json.loads(self.lines()[-1])["x"], ["B"])

    def test_size_budget(self):
        names = [f"Workstream {i}: something fairly descriptive" for i in range(8)]
        tracks = [track(n, 10, "In progress") for n in names]
        H.record_report(self.root, tracks, 1_795_965_360, "52f38cc0123")
        sizes = []
        for step in range(1, 30):
            tracks[step % 8] = track(names[step % 8], 10 + step * 3, "Building the next part")
            rec = H.record_report(self.root, tracks, 1_795_965_360 + step * 600, "52f38cc0123")
            assert rec is not None
            sizes.append(len(H.encode(rec).encode("utf-8")) + 1)
        self.assertLess(max(sizes), 300, sizes)

    def test_unwritable_project_is_silent(self):
        (self.root / H.HISTORY_DIR).write_text("a file where the folder should be")
        self.assertIsNone(H.record_report(self.root, [track("A")], 1, None))

    def test_malformed_lines_skipped(self):
        H.record_report(self.root, [track("A", 10)], 100, None)
        with H.path_for(self.root).open("a") as f:
            f.write("not json\n[1,2]\n")
        self.assertEqual(H.replay(H.read(self.root))["A"]["p"], 10)


class ReplayDiffTests(TempProject):
    def build(self):
        H.record_report(self.root, [track("A", 10), track("B", 0, blocked="x")], 100, None)
        H.record_milestone(self.root, [track("A", 50), track("B", 0, blocked="x")], 200, None, "Beta", "A")
        H.record_report(self.root, [track("A", 80), track("B", 20), track("C", 5, waiting="y")], 300, None)
        return H.read(self.root)

    def test_replay_at_points(self):
        recs = self.build()
        self.assertEqual(H.replay(recs, until=150)["A"]["p"], 10)
        self.assertEqual(H.replay(recs, until=250)["A"]["p"], 50)
        self.assertEqual(set(H.replay(recs)), {"A", "B", "C"})
        where = H.resolve(recs, "Beta", lambda cmd: None)
        state, used = H.state_at(recs, where)
        self.assertEqual((state["A"]["p"], used), (50, 2))

    def test_milestone_record(self):
        recs = self.build()
        m = [r for r in recs if r["k"] == "m"][0]
        self.assertEqual((m["n"], m["tr"], m["c"]["A"]), ("Beta", "A", {"p": 50}))
        self.assertIn("◆ Beta [A]", "\n".join(H.log_lines(recs)))

    def test_diff(self):
        recs = self.build()
        d = H.diff_states(H.replay(recs, until=150), H.replay(recs))
        self.assertEqual(d["MOVED"], ["A  10% → 80%  (+70)", "B  0% → 20%  (+20)"])
        self.assertEqual(d["UNBLOCKED"], ["B"])
        self.assertEqual(d["NEWLY WAITING ON YOU"], ["C"])
        self.assertEqual(d["ADDED"], ["C  5%"])
        d = H.diff_states(H.replay(recs), {"A": H.replay(recs)["A"]})
        self.assertEqual(d["REMOVED"], ["B  was 20%", "C  was 5%"])

    def test_inferred_never_counts_as_progress(self):
        self.build()
        H.append(self.root, {"v": 1, "t": 50, "h": None, "k": "i", "n": "tag v1", "id": "tag:v1",
                             "c": {"A": {"p": 99}}})  # even a malformed inferred line is ignored
        recs = H.read(self.root)
        self.assertEqual(H.replay(recs)["A"]["p"], 80)
        self.assertEqual(H.replay(recs, until=60), {})
        log = H.log_lines(recs)
        self.assertTrue(log[0].split()[2] == "inferred" and "not tracked progress" in log[0], log[0])
        self.assertIn("INFERRED FROM GIT (1; not tracked progress)", "\n".join(H.timeline_lines(recs, 35)))

    def test_timeline_grid_style(self):
        lines = H.timeline_lines(self.build(), 35)
        self.assertTrue(lines[0].startswith("TRACK".ljust(35) + "HISTORY (3 points)"))
        row = next(l for l in lines if l.startswith("A "))
        self.assertEqual(row[35:38], "░▓▓")
        self.assertTrue(row.rstrip().endswith("10→80%"))
        self.assertIn("MILESTONES", "\n".join(lines))

    def test_bad_point(self):
        with self.assertRaises(ValueError):
            H.resolve(self.build(), "not-a-thing", lambda cmd: None)


def cli(args, cwd, env=None):
    return subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd, capture_output=True, text=True,
                          env=dict(os.environ, **(env or {})))


@unittest.skipUnless(shutil.which("git"), "git not installed")
class GitTests(TempProject):
    def git(self, *a):
        return subprocess.run(["git", *a], cwd=self.root, capture_output=True, text=True,
                              env=dict(os.environ, **GIT_ENV))

    def run_cli(self, *a):
        r = cli(list(a), self.root, GIT_ENV)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("commit", "-q", "--allow-empty", "-m", "root")
        self.git("tag", "v0.1")

    def test_cli_records_milestone_tag_and_show_at(self):
        self.run_cli("init")
        self.run_cli("set", "First track", "--remove")
        self.run_cli("set", "API", "-p", "20")
        self.run_cli("show", "--no-signals")
        self.run_cli("show", "--no-signals")                   # unchanged: no new line
        self.assertEqual(len(self.lines()), 1)
        self.run_cli("set", "API", "-p", "60")
        out = self.run_cli("milestone", "Beta 1", "--track", "API", "--tag")
        self.assertIn("tagged status/beta-1", out)
        self.assertIn("status/beta-1", self.git("tag").stdout)
        r = cli(["milestone", "Beta 1", "--tag"], self.root, GIT_ENV)
        self.assertEqual(r.returncode, 2)                      # tag exists: refused
        self.assertIn("already exists", r.stderr)
        self.run_cli("set", "API", "-p", "90")
        out = self.run_cli("show", "--at", "Beta 1")
        self.assertIn("as of milestone Beta 1", out)
        self.assertIn(" ~60%", out)
        self.assertIn("OVERALL", out)
        self.assertIn("API  60% → 90%", self.run_cli("diff", "Beta 1"))
        self.assertIn("◆ Beta 1 [API]", self.run_cli("log"))
        self.assertIn("HISTORY (", self.run_cli("timeline"))
        today = S.dt.date.today().isoformat()
        self.assertIn(" ~90%", self.run_cli("show", "--at", today))
        self.assertEqual(len(self.run_cli("log").splitlines()), len(self.lines()))

    def test_bare_date_is_the_local_day(self):
        """Regression: a US evening is already tomorrow in UTC; `--at today` must include it."""
        import time
        old = os.environ.get("TZ")
        os.environ["TZ"] = "America/New_York"
        time.tzset()
        try:
            evening = H.parse_date("2026-11-29T21:30")          # local, = 02:30 UTC on the 30th
            end = H.parse_date("2026-11-29")
            assert evening is not None and end is not None
            self.assertLess(evening, end)
            self.assertEqual(S.dt.datetime.fromtimestamp(end).strftime("%Y-%m-%d %H:%M:%S"),
                             "2026-11-29 23:59:59")
            self.assertEqual(H.parse_date("2026-11-30T02:30:00Z"), evening)
        finally:
            if old is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = old
            time.tzset()

    def test_show_mark_off_and_json_do_not_record(self):
        self.run_cli("init")
        self.run_cli("show", "--no-mark", "--no-signals")
        self.run_cli("json", "--no-signals")
        self.assertEqual(self.lines(), [])

    def test_git_show_fallback_for_boards_older_than_history(self):
        self.run_cli("init", "--title", "Old")
        self.run_cli("set", "Legacy", "-p", "40")
        H.path_for(self.root).unlink()                       # as if made before 0.3.0
        self.git("add", "STATUS.md")
        self.git("commit", "-q", "-m", "board")
        sha = self.git("rev-parse", "--short", "HEAD").stdout.strip()
        out = self.run_cli("show", "--at", sha)
        self.assertIn(f"from git show {sha}:STATUS.md", out)
        self.assertIn("Legacy", out)
        self.assertIn("EVIDENCE", out)
        r = cli(["show", "--at", "v0.1"], self.root, GIT_ENV)  # before the board existed
        self.assertEqual(r.returncode, 2)
        self.assertIn("status backfill", r.stderr)

    def test_backfill_infers_and_is_idempotent(self):
        self.run_cli("init")
        self.git("commit", "-q", "--allow-empty", "-m", "two")
        self.git("tag", "v0.2")
        out = self.run_cli("backfill")
        self.assertIn("repository created (first commit", out)
        self.assertIn("tag v0.1", out)
        self.assertIn("tag v0.2", out)
        self.assertIn("merged PRs skipped", out)               # STATUS_NO_GH
        n = len(self.lines())
        self.assertIn("nothing to add", self.run_cli("backfill"))
        self.assertEqual(len(self.lines()), n)
        recs = H.read(self.root)
        self.assertTrue(all(r["k"] == "i" and "c" not in r for r in recs))
        self.assertEqual(H.replay(recs), {})                  # no tracked progress invented

    def test_weekly_counts_only_finished_weeks(self):
        old = "2026-01-05T12:00:00Z"
        env = dict(os.environ, **GIT_ENV, GIT_AUTHOR_DATE=old, GIT_COMMITTER_DATE=old)
        for i in range(3):
            subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", str(i)], cwd=self.root, env=env)
        events = H.infer(lambda cmd: S._run(cmd, self.root), now=1_795_965_360, use_gh=False)
        weeks = [e for e in events if e["id"].startswith("week:")]
        self.assertIn("week 2026-W02: 3 commits", [e["n"] for e in weeks])
        this_week, _ = H.week_label(1_795_965_360)
        self.assertNotIn(f"week:{this_week}", [e["id"] for e in weeks])

    def test_gh_merged_prs_with_a_fake_runner(self):
        prs = json.dumps([{"number": 7, "title": "Add  login\npage", "mergedAt": "2026-03-01T10:00:00Z"}])
        run = lambda cmd: prs if cmd[0] == "gh" else S._run(cmd, self.root)  # noqa: E731
        events = H.infer(run, now=1_795_965_360, use_gh=True)
        self.assertIn("PR #7 merged: Add login page", [e["n"] for e in events])


class GoldenUnaffectedTests(unittest.TestCase):
    def test_golden_still_identical_with_history_recording(self):
        got = golden_cases.cases(S)
        for name, text in got.items():
            want = (golden_cases.GOLDEN / f"{name}.txt").read_bytes().decode("utf-8")
            self.assertEqual(text, want, name)


if __name__ == "__main__":
    unittest.main()
