#!/usr/bin/env python3
"""Install, check and uninstall the status capability for any agent harness.

    python3 scripts/capability.py install      # idempotent; reruns say "unchanged"
    python3 scripts/capability.py check        # verify receipts and run the installed copy
    python3 scripts/capability.py uninstall    # remove only what install wrote
    python3 scripts/capability.py plan         # show what install would write

The installer itself runs on any python3 (3.9+); it finds a Python 3.11+ for
the installed command and writes that interpreter's absolute path into the
launcher, so an older system python3 earlier on PATH cannot break it.
Standard library only. No network. Writes only into the skill
folders it lists and one launcher (default ~/.local/bin/status). Never edits a
harness's settings files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAPABILITY_ID = "amplifier-capability-smart-status"
SKILL_NAME = "smart-status"
LEGACY_SKILL_NAMES = ("status",)  # before 0.3.1; collided with Claude Code's built-in /status
RECEIPT = ".capability-receipt.json"
MARKER = "# amplifier-capability-smart-status launcher (written by scripts/capability.py)"
# Before 0.3.1 the project was amplifier-capability-status. Its receipts and launcher
# are still ours: recognised so a rerun migrates them instead of refusing them.
LEGACY_IDS = ("amplifier-capability-status",)
MARKERS = (MARKER, "# amplifier-capability-status launcher (written by scripts/capability.py)")


def is_our_launcher(path: Path) -> bool:
    return path.is_file() and any(m in path.read_text(errors="replace") for m in MARKERS)
SKIP = {"__pycache__", ".DS_Store", RECEIPT}
NEXT = "Next: {bin} --version, then in a project: {bin} init && {bin} show"


class InstallError(Exception):
    pass


# -------------------------------------------------------------- python ----

PY_OK = "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"


def find_python() -> str:
    """Absolute path of a Python 3.11+ to run the installed command with."""
    if sys.version_info >= (3, 11):
        return os.path.abspath(sys.executable)  # not resolved: keep a stable symlink
    seen = set()
    names = [f"python3.{m}" for m in range(20, 10, -1)] + ["python3"]
    paths = [shutil.which(n) for n in names] + ["/opt/homebrew/bin/python3", "/usr/local/bin/python3"]
    for c in paths:
        if not c or c in seen or not os.access(c, os.X_OK):
            continue
        seen.add(c)
        try:
            if subprocess.run([c, "-c", PY_OK], capture_output=True, timeout=20).returncode == 0:
                return os.path.abspath(c)  # e.g. /opt/homebrew/bin/python3.13, not the Cellar path
        except (OSError, subprocess.TimeoutExpired):
            pass
    raise InstallError(f"status needs Python 3.11 or newer; this is {sys.version.split()[0]} and no "
                       "python3.11+ was found on PATH. Install one (e.g. `brew install python` or "
                       "`uv python install 3.12`) and rerun.")


# ------------------------------------------------------------- payload ----

def version() -> str:
    pkg = ROOT / "src" / "amplifier_capability_smart_status"
    for name in ("__init__.py", "core.py"):
        try:
            m = re.search(r'^VERSION\s*=\s*"([^"]+)"', (pkg / name).read_text(encoding="utf-8"), re.M)
        except OSError:
            continue
        if m:
            return m.group(1)
    return "unknown"


def revision() -> str | None:
    try:
        p = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                           text=True, timeout=5, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() or None if p.returncode == 0 else None


def payload() -> dict[str, bytes]:
    """Relative path inside <dest>/status/ -> file bytes."""
    files: dict[str, bytes] = {}
    skill = ROOT / "skills" / SKILL_NAME
    pkg = ROOT / "src" / "amplifier_capability_smart_status"
    if not (skill / "SKILL.md").is_file():
        raise InstallError(f"missing {skill / 'SKILL.md'}; run this from a full checkout")
    if not (pkg / "core.py").is_file():
        raise InstallError(f"missing {pkg / 'core.py'}; run this from a full checkout")
    for path in sorted(skill.rglob("*")):
        rel = path.relative_to(skill)
        if path.is_file() and not path.is_symlink() and not SKIP & set(rel.parts):
            files[rel.as_posix()] = path.read_bytes()
    for path in sorted(pkg.glob("*.py")):
        files[f"scripts/amplifier_capability_smart_status/{path.name}"] = path.read_bytes()
    return files


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# -------------------------------------------------------- destinations ----

def candidates() -> list[tuple[Path, Path]]:
    """(harness folder, skills folder) pairs, in priority order."""
    home = Path(os.environ.get("HOME") or Path.home())
    return [(home / ".claude", home / ".claude" / "skills"),
            (home / ".agents", home / ".agents" / "skills"),
            (home / ".codex", home / ".codex" / "skills"),
            (home / ".config" / "opencode", home / ".config" / "opencode" / "skills"),
            (home / ".opencode", home / ".opencode" / "skills"),
            (home / ".gemini" / "config", home / ".gemini" / "config" / "skills"),
            (home / ".gemini", home / ".gemini" / "skills")]


def destinations(args) -> list[Path]:
    if args.dest:
        return [Path(d).expanduser().resolve() for d in args.dest]
    found = [skills for harness, skills in candidates() if harness.is_dir()]
    return found or [candidates()[1][1]]


def installed(args) -> list[Path]:
    """Skill folders that hold a status install with our receipt."""
    roots = [Path(d).expanduser().resolve() for d in args.dest] if args.dest else \
        [skills for _, skills in candidates()]
    return [r / SKILL_NAME for r in roots if (r / SKILL_NAME / RECEIPT).is_file()]


def legacy_installed(args) -> list[Path]:
    """Our installs under a former skill name (owned: the receipt carries our id)."""
    roots = [Path(d).expanduser().resolve() for d in args.dest] if args.dest else \
        [skills for _, skills in candidates()]
    return [r / n for r in roots for n in LEGACY_SKILL_NAMES
            if read_receipt(r / n) is not None]


def bin_path(args) -> Path:
    home = Path(os.environ.get("HOME") or Path.home())
    return Path(args.bin_dir).expanduser() / args.bin_name if args.bin_dir else \
        home / ".local" / "bin" / args.bin_name


# ------------------------------------------------------------ receipts ----

def read_receipt(target: Path) -> dict | None:
    try:
        data = json.loads((target / RECEIPT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("id") in (CAPABILITY_ID, *LEGACY_IDS) else None


def edited_files(target: Path, receipt: dict) -> list[str]:
    out = []
    for rel, digest in (receipt.get("files") or {}).items():
        p = target / rel
        if p.is_file() and sha(p.read_bytes()) != digest:
            out.append(rel)
    return out


def missing_files(target: Path, receipt: dict) -> list[str]:
    return [rel for rel in (receipt.get("files") or {}) if not (target / rel).is_file()]


def launcher_text(target: Path, python: str) -> str:
    return (f"#!/bin/sh\n{MARKER}\n# Safe to delete; `scripts/capability.py uninstall` removes it.\n"
            f'exec "{python}" "{target / "scripts" / "status"}" "$@"\n')


# ------------------------------------------------------------ commands ----

def plan_target(target: Path, files: dict[str, bytes], force: bool) -> tuple[str, str]:
    """Return (action, detail): action is install, update, unchanged or refuse."""
    if not target.exists():
        return "install", ""
    receipt = read_receipt(target)
    if receipt is None:
        if force:
            return "update", "replacing a folder this installer did not write (--force)"
        return "refuse", (f"{target} exists and was not installed by this tool. Move it aside, "
                          "pick another --dest, or pass --force to replace it.")
    edited = edited_files(target, receipt)
    if edited and not force:
        return "refuse", (f"{target} has edited files: {', '.join(edited)}. "
                          "Keep your edits elsewhere or pass --force to overwrite them.")
    want = {rel: sha(data) for rel, data in files.items()}
    if want == receipt.get("files") and not missing_files(target, receipt) and not edited:
        return "unchanged", ""
    return "update", ""


def write_target(target: Path, files: dict[str, bytes]) -> list[Path]:
    old = read_receipt(target) or {}
    created_parent = bool(old.get("created_parent")) if old else not target.parent.exists()
    written = []
    for rel, data in files.items():
        p = target / rel
        if p.is_file() and p.read_bytes() == data:
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        if rel == "scripts/status":
            p.chmod(0o755)
        written.append(p)
    for rel in old.get("files") or {}:
        if rel not in files:
            (target / rel).unlink(missing_ok=True)
            _prune(target / rel, target)
    receipt = {"id": CAPABILITY_ID, "version": version(), "source": str(ROOT),
               "revision": revision(), "created_parent": created_parent,
               "files": {rel: sha(d) for rel, d in files.items()}}
    (target / RECEIPT).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    written.append(target / RECEIPT)
    return written


def _prune(path: Path, stop: Path) -> None:
    d = path.parent
    while d != stop and d.is_relative_to(stop):
        try:
            d.rmdir()
        except OSError:
            return
        d = d.parent


def _verb(action: str, dry_run: bool) -> str:
    if action == "unchanged":
        return "unchanged"
    return ("would " + action) if dry_run else {"install": "installed", "update": "updated"}[action]


def cmd_install(args, dry_run: bool = False) -> int:
    files = payload()
    targets = [d / SKILL_NAME for d in destinations(args)]
    plans = [(t, *plan_target(t, files, args.force)) for t in targets]
    refused = [(t, why) for t, action, why in plans if action == "refuse"]
    launcher = None if args.no_bin else bin_path(args)
    python = find_python()
    want_launcher = launcher_text(targets[0], python)
    launcher_action = None
    if launcher is not None:
        if not launcher.exists() and not launcher.is_symlink():
            launcher_action = "install"
        elif is_our_launcher(launcher):
            launcher_action = "unchanged" if launcher.read_text() == want_launcher else "update"
        elif args.force:
            launcher_action = "update"
        else:
            refused.append((launcher, f"{launcher} exists and is not ours. Use --bin-name pstatus "
                            "(fish has a builtin `status`), --bin-dir DIR, --no-bin, or --force."))
    if refused:
        for t, why in refused:
            print(f"refused: {why}", file=sys.stderr)
        print("Nothing written.", file=sys.stderr)
        return 1
    print(f"{CAPABILITY_ID} {version()} from {ROOT} (runs with {python})")
    for t, action, why in plans:
        print(f"{_verb(action, dry_run)}: {t}" + (f"  ({why})" if why else ""))
    if launcher is not None and launcher_action is not None:
        print(f"{_verb(launcher_action, dry_run)}: launcher {launcher} -> "
              f"{targets[0] / 'scripts' / 'status'}")
    legacy = legacy_installed(args)
    for old in legacy:
        edited = edited_files(old, read_receipt(old) or {})
        if edited:
            print(f"kept old {old} (renamed to {SKILL_NAME}; it has edited files: {', '.join(edited)}; "
                  "remove it yourself)")
        else:
            print(f"{'would remove' if dry_run else 'removed'} old {old} (the skill is now {SKILL_NAME})")
    if dry_run:
        print("Nothing written (plan only).")
        return 0
    for old in legacy:
        if not edited_files(old, read_receipt(old) or {}):
            remove_target(old, quiet=True)
    for t, action, _ in plans:
        if action == "unchanged":
            continue
        if action == "update" and read_receipt(t) is None and t.exists():
            shutil.rmtree(t)  # --force over a foreign folder
        for p in write_target(t, files):
            print(f"  wrote {p}")
    if launcher is not None and launcher_action in ("install", "update"):
        launcher.parent.mkdir(parents=True, exist_ok=True)
        if launcher.is_symlink() or launcher.exists():
            launcher.unlink()
        launcher.write_text(want_launcher, encoding="utf-8")
        launcher.chmod(0o755)
        print(f"  wrote {launcher}")
    name = args.bin_name if launcher is not None else f'"{python}" "{targets[0] / "scripts" / "status"}"'
    path_entries = {os.path.normpath(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p}
    if launcher is not None and os.path.normpath(str(launcher.parent)) not in path_entries:
        print(f"Note: {launcher.parent} is not on PATH; add it, or call {launcher} directly.")
        name = str(launcher)
    print(NEXT.format(bin=name))
    return 0


def remove_target(t: Path, quiet: bool = False) -> None:
    """Remove the receipt-owned files of one install, then empty folders it created."""
    say = (lambda msg: None) if quiet else print
    receipt = read_receipt(t) or {}
    for cache in [p for p in t.rglob("__pycache__") if p.is_dir()]:
        shutil.rmtree(cache, ignore_errors=True)  # bytecode from running the installed copy
    for rel in receipt.get("files") or {}:
        p = t / rel
        if p.is_file():
            p.unlink()
            say(f"removed {p}")
        _prune(p, t)
    (t / RECEIPT).unlink(missing_ok=True)
    say(f"removed {t / RECEIPT}")
    try:
        t.rmdir()
        say(f"removed {t}")
        if receipt.get("created_parent"):
            try:
                t.parent.rmdir()
                say(f"removed {t.parent}")
            except OSError:
                pass
    except OSError:
        print(f"kept {t} (it holds files this installer did not write)")


def cmd_uninstall(args) -> int:
    targets = installed(args) + legacy_installed(args)
    launcher = None if args.no_bin else bin_path(args)
    ours = launcher is not None and is_our_launcher(launcher)
    if not targets and not ours:
        print("nothing to uninstall")
        return 0
    bad = []
    for t in targets:
        receipt = read_receipt(t) or {}
        edited = edited_files(t, receipt)
        if edited and not args.force:
            bad.append(f"{t} has edited files: {', '.join(edited)} (pass --force to remove anyway)")
    if bad:
        for b in bad:
            print(f"refused: {b}", file=sys.stderr)
        print("Nothing removed.", file=sys.stderr)
        return 1
    for t in targets:
        remove_target(t)
    if ours and launcher is not None:
        launcher.unlink()
        print(f"removed {launcher}")
    return 0


def cmd_check(args) -> int:
    targets = installed(args)
    ok = True

    def report(passed: bool, what: str) -> None:
        nonlocal ok
        ok = ok and passed
        print(f"{'PASS' if passed else 'FAIL'}  {what}")

    if not targets:
        report(False, "no install found (run: python3 scripts/capability.py install)")
        return 1
    python = find_python()
    for t in targets:
        receipt = read_receipt(t) or {}
        edited, missing = edited_files(t, receipt), missing_files(t, receipt)
        report(not edited and not missing, f"{t}: {len(receipt.get('files') or {})} files match receipt"
               + (f"; edited {edited}" if edited else "") + (f"; missing {missing}" if missing else ""))
        script = t / "scripts" / "status"
        r = _run([python, str(script), "--version"])
        got = "did not run" if r is None else (r.stdout.strip() or r.stderr.strip())
        report(r is not None and r.returncode == 0 and r.stdout.strip() == receipt.get("version"),
               f"{script} --version -> {got}")
        with tempfile.TemporaryDirectory() as tmp:
            a = _run([python, str(script), "init", "--title", "Check"], cwd=tmp)
            b = _run([python, str(script), "show", "--no-signals", "--no-mark"], cwd=tmp)
            report(bool(a and a.returncode == 0 and b and b.returncode == 0 and "CHECK OVERALL" in b.stdout),
                   "status init && status show in a temp project")
    launcher = None if args.no_bin else bin_path(args)
    if launcher is not None and launcher.exists():
        mine = is_our_launcher(launcher)
        r = _run([str(launcher), "--version"]) if mine else None
        report(bool(mine and r and r.returncode == 0),
               f"launcher {launcher}" + ("" if mine else " is not ours"))
        if mine:  # the command a user or agent actually types, not just --version
            with tempfile.TemporaryDirectory() as tmp:
                a = _run([str(launcher), "init", "--title", "Check"], cwd=tmp)
                b = _run([str(launcher), "show", "--no-signals", "--no-mark"], cwd=tmp)
                err = (a.stderr.strip() if a and a.returncode else "") or (b.stderr.strip() if b and b.returncode else "")
                report(bool(a and a.returncode == 0 and b and b.returncode == 0 and "CHECK OVERALL" in b.stdout),
                       f"{launcher.name} init && {launcher.name} show" + (f": {err}" if err else ""))
    return 0 if ok else 1


def _run(cmd: list[str], cwd: str | None = None) -> subprocess.CompletedProcess[str] | None:
    env = dict(os.environ, STATUS_NO_GIT="1", STATUS_NO_GH="1")
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="capability.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, text in (("install", "copy the skill and library into skill folders, add a launcher"),
                       ("plan", "show what install would do; write nothing"),
                       ("check", "verify receipts and run the installed copy"),
                       ("uninstall", "remove only what install wrote")):
        s = sub.add_parser(name, help=text)
        s.add_argument("--dest", action="append",
                       help="skills folder to use (repeatable); default: detected harness folders")
        s.add_argument("--bin-dir", help="launcher folder (default ~/.local/bin)")
        s.add_argument("--bin-name", default="status", help="launcher name (fish users: pstatus)")
        s.add_argument("--no-bin", action="store_true", help="do not write or touch a launcher")
        if name in ("install", "plan", "uninstall"):
            s.add_argument("--force", action="store_true",
                           help="replace or remove edited or foreign files")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "install":
            return cmd_install(args)
        if args.cmd == "plan":
            return cmd_install(args, dry_run=True)
        if args.cmd == "check":
            return cmd_check(args)
        return cmd_uninstall(args)
    except InstallError as e:
        print(f"capability.py: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
