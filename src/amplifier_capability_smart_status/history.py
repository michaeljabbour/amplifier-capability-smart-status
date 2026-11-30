"""Status history: an append-only, committed record of reports and milestones.

The file is `status/history.jsonl` beside STATUS.md. Each line is one compact JSON
record and lines are never rewritten. A report stores only what changed since the
state replayed from earlier lines, so a typical single-track change costs about
100 bytes. Record keys:

    v   schema version (1)
    t   unix time (int)
    h   short git HEAD at the time, or null
    k   kind: "r" report, "m" milestone, "i" inferred from git (backfill)
    c   {track: {p: percent, s: state, b: blocked 0/1, w: waiting 0/1, e: evidence 0/1}}
        changed fields only; the first record holds the full state
    x   [tracks removed since the previous state]
    n   milestone name or inferred event description
    tr  milestone track (optional)
    id  stable id of an inferred event, so `backfill` never adds it twice

Inferred records carry no track data: they mark when things happened according to
git and are never shown as tracked progress.

Python 3.11+ standard library only.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Callable

HISTORY_DIR = "status"
HISTORY_FILE = "history.jsonl"
SCHEMA = 1
FIELDS = ("p", "s", "b", "w", "e")
SPARK = "░▒▓█"  # same shade family as the grid's █ and ░

Runner = Callable[[list[str]], "str | None"]


# ------------------------------------------------------------ records ----

def path_for(root: Path) -> Path:
    return root / HISTORY_DIR / HISTORY_FILE


def snapshot(tracks: list[dict]) -> dict[str, dict]:
    """The recorded fields of each normalized track, keyed by name."""
    out = {}
    for t in tracks:
        out[t["name"]] = {"p": int(t["percent"]), "s": t["state"],
                          "b": 1 if t["blocked_by"] else 0,
                          "w": 1 if t["waiting_on_user"] else 0,
                          "e": 1 if t["evidence"] else 0}
    return out


def delta(prev: dict[str, dict], cur: dict[str, dict]) -> tuple[dict[str, dict], list[str]]:
    """(changed fields per track, removed track names) from prev to cur."""
    changed = {}
    for name, fields in cur.items():
        old = prev.get(name)
        diff = {k: v for k, v in fields.items() if old is None or old.get(k) != v}
        if diff:
            changed[name] = diff
    removed = [n for n in prev if n not in cur]
    return changed, removed


def apply(state: dict[str, dict], rec: dict) -> None:
    for name in rec.get("x") or []:
        state.pop(name, None)
    for name, fields in (rec.get("c") or {}).items():
        base = state.get(name) or {"p": 0, "s": "", "b": 0, "w": 0, "e": 0}
        state[name] = {**base, **{k: v for k, v in fields.items() if k in FIELDS}}


def read(root: Path) -> list[dict]:
    """All records in file order. Malformed lines are skipped, never fatal."""
    p = path_for(root)
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and isinstance(rec.get("t"), (int, float)):
            out.append(rec)
    return out


def replay(records: list[dict], until: float | None = None,
           upto_index: int | None = None) -> dict[str, dict]:
    """Tracked state after every report and milestone at or before `until`."""
    state: dict[str, dict] = {}
    for i, rec in enumerate(records):
        if upto_index is not None and i > upto_index:
            break
        if rec.get("k") == "i" or (until is not None and rec["t"] > until):
            continue
        apply(state, rec)
    return state


def encode(rec: dict) -> str:
    return json.dumps(rec, ensure_ascii=False, separators=(",", ":"))


def append(root: Path, rec: dict) -> bool:
    """Append one line. False when the project is read-only (never raises)."""
    p = path_for(root)
    try:
        p.parent.mkdir(exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(encode(rec) + "\n")
        return True
    except OSError:
        return False


def make(kind: str, now: float, head: str | None, changed: dict, removed: list[str],
         **extra) -> dict:
    rec: dict = {"v": SCHEMA, "t": int(now), "h": (head or None) and head[:7], "k": kind}
    if changed:
        rec["c"] = changed
    if removed:
        rec["x"] = removed
    rec.update({k: v for k, v in extra.items() if v not in (None, "")})
    return rec


def record_report(root: Path, tracks: list[dict], now: float, head: str | None) -> dict | None:
    """Append a report record only when the tracked state changed. Returns it, or None."""
    records = read(root)
    changed, removed = delta(replay(records), snapshot(tracks))
    if not changed and not removed:
        return None
    rec = make("r", now, head, changed, removed)
    return rec if append(root, rec) else None


def record_milestone(root: Path, tracks: list[dict], now: float, head: str | None,
                     name: str, track: str | None = None) -> dict | None:
    """Always append: a milestone is an explicit act. It also carries any pending changes."""
    changed, removed = delta(replay(read(root)), snapshot(tracks))
    rec = make("m", now, head, changed, removed, n=name, tr=track)
    return rec if append(root, rec) else None


# ---------------------------------------------------------- time points ----

def parse_date(text: str) -> float | None:
    """ISO date or datetime in the user's local time, as `status log` shows them.
    A bare date means the end of that local day; an explicit offset or Z is honoured."""
    s = text.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        d = dt.datetime.fromisoformat(s)  # naive = local midnight
        return (d + dt.timedelta(days=1)).timestamp() - 1
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.timestamp()  # naive datetimes are local time


def find_milestone(records: list[dict], name: str) -> int | None:
    """Index of the latest milestone with this name (exact, then case-insensitive)."""
    hits = [i for i, r in enumerate(records) if r.get("k") == "m" and r.get("n") == name]
    if not hits:
        low = name.lower()
        hits = [i for i, r in enumerate(records) if r.get("k") == "m" and str(r.get("n", "")).lower() == low]
    return hits[-1] if hits else None


def resolve(records: list[dict], point: str, run: Runner) -> dict:
    """Turn a milestone name, date or git revision into {kind, label, t, index, rev}."""
    i = find_milestone(records, point)
    if i is not None:
        r = records[i]
        return {"kind": "milestone", "label": f"milestone {r.get('n')}", "t": float(r["t"]),
                "index": i, "rev": r.get("h")}
    t = parse_date(point)
    if t is not None:
        rev = (run(["git", "rev-list", "-1", f"--before={int(t)}", "HEAD"]) or "").strip() or None
        return {"kind": "date", "label": point, "t": t, "index": None, "rev": rev}
    sha = (run(["git", "rev-parse", "--verify", "--quiet", f"{point}^{{commit}}"]) or "").strip()
    if sha:
        ct = (run(["git", "log", "-1", "--format=%ct", sha]) or "").strip()
        return {"kind": "commit", "label": f"commit {sha[:7]}", "t": float(ct) if ct.isdigit() else None,
                "index": None, "rev": sha}
    raise ValueError(f"'{point}' is not a milestone, a date (YYYY-MM-DD) or a git revision")


def state_at(records: list[dict], where: dict) -> tuple[dict[str, dict], int]:
    """(replayed state, number of tracked records used) at a resolved point."""
    used = [i for i, r in enumerate(records) if r.get("k") != "i"
            and (where["index"] is None or i <= where["index"])
            and (where["t"] is None or r["t"] <= where["t"])]
    if not used:
        return {}, 0
    return replay(records, until=where["t"], upto_index=where["index"]), len(used)


def as_tracks(state: dict[str, dict]) -> list[dict]:
    """Replayed state as raw track dicts for the normal renderer (normalize them first).

    Only flags are recorded, so blocked/waiting text is a placeholder and evidence
    is a marker that keeps the estimate (~) display faithful."""
    return [{"name": n, "percent": f["p"], "state": f["s"],
             "blocked_by": "yes" if f["b"] else "", "waiting_on_user": "yes" if f["w"] else "",
             "evidence": ["recorded"] if f["e"] else []} for n, f in state.items()]


# -------------------------------------------------------------- views ----

def when(t: float) -> str:
    return dt.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")


def describe(prev: dict[str, dict], rec: dict) -> str:
    parts = []
    for name in rec.get("x") or []:
        parts.append(f"-{name}")
    for name, f in (rec.get("c") or {}).items():
        old = prev.get(name)
        if old is None:
            parts.append(f"+{name} {f.get('p', 0)}%")
            continue
        bits = []
        if "p" in f:
            bits.append(f"{old['p']}→{f['p']}%")
        if "b" in f:
            bits.append("blocked" if f["b"] else "unblocked")
        if "w" in f:
            bits.append("waiting on you" if f["w"] else "no longer waiting")
        if "s" in f and not bits:
            bits.append(f'"{f["s"]}"' if f["s"] else "state cleared")
        if "e" in f and not bits:
            bits.append("evidence linked" if f["e"] else "evidence cleared")
        parts.append(f"{name} {', '.join(bits)}")
    return "; ".join(parts)


def log_lines(records: list[dict]) -> list[str]:
    """One line per record, oldest first. Inferred events are labelled as such."""
    state: dict[str, dict] = {}
    rows = []
    for i, rec in enumerate(records):
        prev = {k: dict(v) for k, v in state.items()}
        if rec.get("k") != "i":
            apply(state, rec)
        rows.append((rec["t"], i, rec, prev))
    out = []
    for t, _, rec, prev in sorted(rows, key=lambda r: (r[0], r[1])):
        head = rec.get("h") or "-------"
        kind = {"r": "report", "m": "milestone", "i": "inferred"}.get(rec.get("k", ""), "?")
        text = describe(prev, rec)
        if rec.get("k") == "m":
            text = f"◆ {rec.get('n')}" + (f" [{rec['tr']}]" if rec.get("tr") else "") + (f"; {text}" if text else "")
        elif rec.get("k") == "i":
            text = f"{rec.get('n')} (inferred from git, not tracked progress)"
        out.append(f"{when(t)}  {kind:<9}  {head:<7}  {text or '(no change)'}")
    return out


def diff_states(a: dict[str, dict], b: dict[str, dict]) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"MOVED": [], "UNBLOCKED": [], "NEWLY BLOCKED": [],
                                      "NEWLY WAITING ON YOU": [], "NO LONGER WAITING": [],
                                      "ADDED": [], "REMOVED": []}
    for name, fb in b.items():
        fa = a.get(name)
        if fa is None:
            sections["ADDED"].append(f"{name}  {fb['p']}%")
            if fb["b"]:
                sections["NEWLY BLOCKED"].append(name)
            if fb["w"]:
                sections["NEWLY WAITING ON YOU"].append(name)
            continue
        if fa["p"] != fb["p"]:
            sign = "+" if fb["p"] > fa["p"] else ""
            sections["MOVED"].append(f"{name}  {fa['p']}% → {fb['p']}%  ({sign}{fb['p'] - fa['p']})")
        if fa["b"] and not fb["b"]:
            sections["UNBLOCKED"].append(name)
        if fb["b"] and not fa["b"]:
            sections["NEWLY BLOCKED"].append(name)
        if fb["w"] and not fa["w"]:
            sections["NEWLY WAITING ON YOU"].append(name)
        if fa["w"] and not fb["w"]:
            sections["NO LONGER WAITING"].append(name)
    sections["REMOVED"] = [f"{n}  was {f['p']}%" for n, f in a.items() if n not in b]
    return sections


def spark(p: int) -> str:
    if p >= 100:
        return SPARK[3]
    if p >= 50:
        return SPARK[2]
    if p >= 25:
        return SPARK[1]
    return SPARK[0]


def timeline_lines(records: list[dict], name_w: int, width: int = 40) -> list[str]:
    """Per-track sparkline, one column per tracked record (newest `width`)."""
    tracked = [(i, r) for i, r in enumerate(records) if r.get("k") != "i"]
    tracked.sort(key=lambda x: (x[1]["t"], x[0]))
    states, state = [], {}
    for _, rec in tracked:
        apply(state, rec)
        states.append(({k: dict(v) for k, v in state.items()}, rec))
    states = states[-width:]
    names: list[str] = []
    for st, _ in states:
        names += [n for n in st if n not in names]
    cols = len(states)
    out = ["TRACK".ljust(name_w) + f"HISTORY ({cols} point{'s' if cols != 1 else ''})"]
    if states:
        out[0] += f"  {when(states[0][1]['t'])} → {when(states[-1][1]['t'])}"
    rule = "─" * (name_w + max(cols, 8) + 12)
    out.append(rule)
    if not states:
        out.append("(no tracked history yet: `status show` or `status set` records it)")
    for n in names:
        cells = "".join(spark(st[n]["p"]) if n in st else " " for st, _ in states)
        last = next((st[n]["p"] for st, _ in reversed(states) if n in st), 0)
        first = next((st[n]["p"] for st, _ in states if n in st), 0)
        out.append(n[:name_w - 2].ljust(name_w) + cells.ljust(max(cols, 8)) + f"  {first}→{last}%")
    if any(r.get("k") == "m" for _, r in states):
        out.append(("MILESTONES".ljust(name_w)
                    + "".join("◆" if r.get("k") == "m" else " " for _, r in states)).rstrip())
    out.append(rule)
    out.append(f"{SPARK[0]} <25%  {SPARK[1]} 25-49%  {SPARK[2]} 50-99%  {SPARK[3]} 100%")
    inferred = sorted((r for r in records if r.get("k") == "i"), key=lambda r: r["t"])
    if inferred:
        out.append("")
        out.append(f"INFERRED FROM GIT ({len(inferred)}; not tracked progress)")
        for r in inferred[-12:]:
            out.append(f"  {when(r['t'])}  {r.get('n')}")
        if len(inferred) > 12:
            out.append(f"  … {len(inferred) - 12} earlier (see `status log`)")
    return out


# ------------------------------------------------------------ backfill ----

def week_label(t: float) -> tuple[str, float]:
    d = dt.datetime.fromtimestamp(t, dt.timezone.utc)
    y, w, _ = d.isocalendar()
    start = (d - dt.timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return f"{y}-W{w:02d}", start.timestamp()


def infer(run: Runner, now: float, use_gh: bool) -> list[dict]:
    """Inferred events from git (and gh when allowed). No track data, ever."""
    events: list[dict] = []
    roots = (run(["git", "rev-list", "--max-parents=0", "HEAD"]) or "").split()
    for sha in roots:
        ct = (run(["git", "log", "-1", "--format=%ct", sha]) or "").strip()
        if ct.isdigit():
            events.append({"id": f"root:{sha[:12]}", "t": int(ct), "h": sha[:7],
                           "n": f"repository created (first commit {sha[:7]})"})
    fmt = "%(refname:short)%09%(creatordate:unix)%09%(objectname:short)"
    for line in (run(["git", "for-each-ref", "refs/tags", f"--format={fmt}"]) or "").splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[1].isdigit():
            events.append({"id": f"tag:{parts[0]}", "t": int(parts[1]), "h": parts[2][:7],
                           "n": f"tag {parts[0]}"})
    if use_gh:
        raw = run(["gh", "pr", "list", "--state", "merged", "--limit", "100",
                   "--json", "number,title,mergedAt"])
        try:
            prs = json.loads(raw) if raw else []
        except ValueError:
            prs = []
        for pr in prs if isinstance(prs, list) else []:
            ts = parse_date(str(pr.get("mergedAt") or ""))
            if ts is not None:
                title = " ".join(str(pr.get("title") or "").split())[:60]
                events.append({"id": f"pr:{pr.get('number')}", "t": int(ts), "h": None,
                               "n": f"PR #{pr.get('number')} merged: {title}"})
    weeks: dict[str, list[float]] = {}
    current, _ = week_label(now)
    for line in (run(["git", "log", "--format=%ct"]) or "").split():
        if line.isdigit():
            label, start = week_label(int(line))
            if label != current:  # only finished weeks, so the count never changes
                weeks.setdefault(label, [start, 0])[1] += 1
    for label, (start, n) in weeks.items():
        events.append({"id": f"week:{label}", "t": int(start), "h": None,
                       "n": f"week {label}: {int(n)} commit{'s' if n != 1 else ''}"})
    return sorted(events, key=lambda e: (e["t"], e["id"]))


def backfill(root: Path, run: Runner, now: float, use_gh: bool) -> list[dict]:
    """Append inferred events not already recorded. Idempotent. Returns what was added."""
    seen = {r.get("id") for r in read(root) if r.get("k") == "i"}
    added = []
    for e in infer(run, now, use_gh):
        if e["id"] in seen:
            continue
        rec = {"v": SCHEMA, "t": e["t"], "h": e["h"], "k": "i", "n": e["n"], "id": e["id"]}
        if not append(root, rec):
            break
        added.append(rec)
    return added
