"""Deterministic render cases for byte-for-byte golden comparison.

`cases(S)` takes the status module (the original status.py or the package) and
returns {name: text}. The clock, timezone and git/gh signals are fixed, and
temporary paths are replaced by <TMP>, so the output depends only on the code.

Regenerate (only when a change to the output is intended and approved):
    python3 tests/golden_cases.py --write
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GOLDEN = HERE / "golden"
NOW = 1_795_965_360.0  # 2026-11-29T15:16:00Z

GRID_SAMPLE = """+++
title = "Warp port"
[[track]]
name = "Plain terminal 0.4.0"
percent = 90
state = "Done; needs tablet test"
evidence = ["x"]
[[track]]
name = "Warp: runs on emulator"
percent = 75
state = "Live now on your screen"
evidence = ["x"]
[[track]]
name = "Warp: on your tablet"
percent = 0
state = "Waiting on you"
evidence = ["x"]
+++
"""

LONG_SAMPLE = ('+++\n[[track]]\nname = "' + "x" * 80 + '"\npercent = 100\n'
               '[[track]]\nname = "short"\npercent = 0\nstate = "' + "s" * 90 + '"\n'
               '[[track]]\nname = "edge"\npercent = 99\nactive = true\n'
               '[[track]]\nname = "zero"\npercent = 5\nblocked_by = "x"\n+++\n')

GIT = {
    "head": "52f38cc0123456789", "branch": "main", "commits_since": 3, "has_remote": True,
    "branches": [{"name": "main", "age": 10, "subject": "m"},
                 {"name": "warp-keyboard", "age": 30, "subject": "k"},
                 {"name": "old", "age": 999_999, "subject": "o"}],
    "worktrees": [{"path": "/x/pw", "branch": "main"},
                  {"path": "/x/pw-kbd", "branch": "warp-keyboard"}],
}
GH = {
    "prs": [{"number": 12, "title": "Warp keyboard: Ctrl and Esc keys on the soft keyboard",
             "state": "OPEN", "isDraft": False, "updatedAt": "2026-11-29T09:00:00Z"},
            {"number": 11, "title": "old", "state": "MERGED", "updatedAt": "2026-11-28T09:00:00Z"}],
    "runs": [{"databaseId": 9, "workflowName": "Warp Android spike (warp-android-build)",
              "status": "in_progress", "conclusion": "", "updatedAt": "2026-11-29T09:04:00Z",
              "headBranch": "warp-keyboard"},
             {"databaseId": 8, "workflowName": "build", "status": "completed",
              "conclusion": "failure", "updatedAt": "2026-11-29T08:50:00Z", "headBranch": "main"}],
}


def _cli(S, argv, cwd: Path, stdin: str = "") -> str:
    out, err = io.StringIO(), io.StringIO()
    old_cwd, old_stdin = os.getcwd(), sys.stdin
    os.chdir(cwd)
    sys.stdin = io.StringIO(stdin)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = S.main(argv)
            except SystemExit as e:  # argparse
                code = e.code
    finally:
        os.chdir(old_cwd)
        sys.stdin = old_stdin
    return f"$ status {' '.join(argv)}\n[exit {code}]\n{out.getvalue()}[stderr]\n{err.getvalue()}"


def cases(S) -> dict[str, str]:
    env_keys = ("TZ", "STATUS_NO_GIT", "STATUS_NO_GH", "STATUS_TOKENS", "STATUS_PROJECT",
                "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_SESSION_ID", "STATUS_SESSION")
    saved_env = {k: os.environ.get(k) for k in env_keys}
    saved_now = S.now_ts
    os.environ.update(TZ="UTC", STATUS_NO_GIT="1", STATUS_NO_GH="1")
    for k in ("STATUS_TOKENS", "STATUS_PROJECT", "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_SESSION_ID",
              "STATUS_SESSION"):  # the golden board is the whole-project view
        os.environ.pop(k, None)
    time.tzset()
    S.now_ts = lambda: NOW
    out: dict[str, str] = {}
    try:
        example = (ROOT / "examples" / "STATUS.md").read_text(encoding="utf-8")
        doc, _ = S.parse_status(example)
        root = Path("/projects/warp")
        out["grid_sample"] = S.render_grid(S.parse_status(GRID_SAMPLE)[0])
        out["grid_long"] = S.render_grid(S.parse_status(LONG_SAMPLE)[0])
        out["board_empty"] = S.render_board(S.parse_status("+++\n+++\n")[0], None, None, NOW)
        out["board_static_example"] = S.render_board(doc, None, None, None)

        state: dict = {}
        reasons = S.due_reasons(None, doc, state, None, None, NOW)
        out["full_example_no_signals"] = S.render_full(root, doc, state, None, None, NOW, reasons)

        state = {"report": {"at": NOW - 240, "head": "aaa", "blocked": [], "prs": {"11": "MERGED"},
                            "runs": [8]}, "turns": 0, "tokens": 12345}
        reasons = S.due_reasons(None, doc, state, GIT, GH, NOW)
        out["full_example_signals"] = S.render_full(root, doc, state, GIT, GH, NOW, reasons)
        js = S.as_json(root, doc, state, GIT, GH, NOW, reasons)
        out["json_example_signals"] = json.dumps(js, indent=2, default=str)
        out["dump_front_example"] = S.dump_front(doc)
        out["agents_snippet"] = S.AGENTS_SNIPPET
        out["prompt_instruction"] = S.PROMPT_INSTRUCTION

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            steps = [
                ["init", "--title", "Demo"],
                ["set", "First track", "--remove"],
                ["set", "API", "--percent", "40", "--state", "Building", "--active",
                 "--owner", "agent:a", "--evidence", "commit 1"],
                ["set", "Deploy", "--waiting", "Approve prod"],
                ["set", "Search", "--blocked-by", "index quota", "--unblocker", "ops"],
                ["set", "api", "--percent", "55%"],
                ["set", "Se", "--rename", "Search v2"],
                ["set", "nope", "--remove"],
                ["due", "-v"],
                ["show"],
                ["due", "-v"],
                ["tick", "--tokens", "500"],
                ["json"],
                ["show", "--no-mark", "--no-signals"],
                ["sync"],
                ["snippet"],
            ]
            log = [_cli(S, a, d) for a in steps]
            out["cli_flow"] = "\n".join(log).replace(str(d), "<TMP>")
            out["cli_status_md"] = (d / "STATUS.md").read_text(encoding="utf-8")
            out["cli_hook_json"] = _cli(S, ["hook", "json", "--event", "turn", "--tokens", "5"],
                                        d).replace(str(d), "<TMP>")
            (d / ".status" / "state.json").unlink()
            payload = json.dumps({"hook_event_name": "UserPromptSubmit", "cwd": str(d)})
            a = _cli(S, ["hook", "claude-code"], d, payload)
            _cli(S, ["set", "X", "--blocked-by", "keys"], d)
            payload = json.dumps({"hook_event_name": "Stop", "cwd": str(d)})
            b = _cli(S, ["hook", "claude-code"], d, payload)
            out["cli_hook_claude"] = (a + "\n" + b).replace(str(d), "<TMP>")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            out["cli_missing"] = "\n".join(_cli(S, a, d) for a in (["due", "-v"], ["show"])
                                           ).replace(str(d), "<TMP>")
    finally:
        S.now_ts = saved_now
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        time.tzset()
    # The release number is the one field allowed to change between versions.
    tag = f'"version": "{S.VERSION}"'
    return {k: v.replace(tag, '"version": "<VERSION>"') for k, v in out.items()}


def _load_module():
    """The implementation under test: the package if it exists, else status.py."""
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT))
    try:
        from amplifier_capability_smart_status import core as S  # type: ignore[import-not-found]
    except ImportError:
        import status as S  # type: ignore[import-not-found,no-redef]  # pre-0.2 layout
    return S


if __name__ == "__main__":
    S = _load_module()
    got = cases(S)
    if "--write" in sys.argv:
        GOLDEN.mkdir(exist_ok=True)
        for name, text in got.items():
            (GOLDEN / f"{name}.txt").write_text(text, encoding="utf-8", newline="")
        print(f"wrote {len(got)} golden files to {GOLDEN} from {S.__file__}")
    else:
        bad = [n for n, t in got.items()
               if (GOLDEN / f"{n}.txt").read_bytes().decode("utf-8") != t]
        print("golden: " + ("all identical" if not bad else "DIFFER: " + ", ".join(bad)))
        sys.exit(1 if bad else 0)
