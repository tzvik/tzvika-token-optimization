#!/usr/bin/env python3
"""Tzvika token optimization: zero-token measurements for Claude Code (Windows, macOS, Linux).

  python audit.py usage [--days 30]      tokens per day / project / model + the 5 heaviest sessions and why
  python audit.py setup                  what every session loads: plugins, MCP servers, skills, hooks,
                                         CLAUDE.md + memory sizes, and which MCP servers went unused
  python audit.py alarm [--day N] [--session N] [--opus 0.6] [--run]
                                         check yesterday against a budget; notify only when over it,
                                         --run then starts ONE Sonnet run that writes a fix list
  python audit.py selftest               check the counting logic

Reads only local Claude Code files. Never prints secrets: for MCP servers only the names are shown.
"""
import collections, datetime as dt, json, os, re, shutil, subprocess, sys
from pathlib import Path

HOME = Path.home()
CLAUDE = HOME / ".claude"
PROJECTS = CLAUDE / "projects"


def work_tokens(u):
    """Fresh input + cache writes + output. Cache reads are cheap and left out."""
    return u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("output_tokens", 0)


def scan(days):
    """One pass over the transcripts. Dedupes repeated lines of the same request."""
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    seen = set()
    day, proj, model = collections.Counter(), collections.Counter(), collections.Counter()
    sess = collections.defaultdict(lambda: {"tokens": 0, "tools": collections.Counter(), "reads": collections.Counter(),
                                            "shots": 0, "agents": 0, "models": collections.Counter(), "project": "",
                                            "day": ""})
    mcp_used = collections.Counter()
    if not PROJECTS.exists():
        return day, proj, model, sess, mcp_used
    for f in PROJECTS.rglob("*.jsonl"):
        try:
            if dt.datetime.fromtimestamp(f.stat().st_mtime, dt.timezone.utc) < since:
                continue
            lines = f.open(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        project = f.relative_to(PROJECTS).parts[0]
        for line in lines:
            if '"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
                msg = d["message"]
                t = dt.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
            except (ValueError, KeyError, TypeError):
                continue
            if t < since:
                continue
            s = sess[d.get("sessionId", f.stem)]
            s["project"], s["day"] = project, t.astimezone().date().isoformat()
            for c in msg.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    name, inp = c.get("name", ""), c.get("input") or {}
                    s["tools"][name] += 1
                    if name.startswith("mcp__"):
                        mcp_used[name.split("__")[1]] += 1
                    if "screenshot" in name.lower() or inp.get("action") in ("screenshot", "zoom"):
                        s["shots"] += 1
                    if name in ("Agent", "Task"):
                        s["agents"] += 1
                    if name == "Read" and inp.get("file_path"):
                        s["reads"][inp["file_path"]] += 1
            rid = d.get("requestId") or d.get("uuid")
            u = msg.get("usage")
            if not u or rid in seen or str(msg.get("model", "")).startswith("<"):
                continue
            seen.add(rid)
            n = work_tokens(u)
            m = str(msg.get("model", "?"))
            fam = next((x for x in ("opus", "sonnet", "haiku", "fable") if x in m), m)
            day[s["day"]] += n
            proj[project] += n
            model[fam] += n
            s["tokens"] += n
            s["models"][fam] += n
    return day, proj, model, sess, mcp_used


def k(n):
    return f"{n / 1e6:.2f}M" if n >= 1e6 else f"{n / 1e3:.0f}K"


def cmd_usage(days=30):
    day, proj, model, sess, _ = scan(days)
    total = sum(day.values())
    print(f"# Usage, last {days} days: {k(total)} work tokens (input + cache writes + output)\n")
    print("## Per day")
    for d in sorted(day):
        print(f"{d}  {k(day[d]):>8}  {'#' * int(40 * day[d] / max(day.values()))}")
    print("\n## Per model")
    for m, n in model.most_common():
        print(f"{m:<10} {k(n):>8}  {100 * n // max(total, 1)}%")
    print("\n## Per project (folder)")
    for p, n in proj.most_common(10):
        print(f"{k(n):>8}  {p}")
    print("\n## 5 heaviest sessions")
    for sid, s in sorted(sess.items(), key=lambda x: -x[1]["tokens"])[:5]:
        reread = [f"{Path(p).name} x{c}" for p, c in s["reads"].most_common(3) if c > 2]
        print(f"- {sid[:8]}  {k(s['tokens'])}  {s['day']}  {s['project'][-40:]}")
        print(f"  models: {dict((m, k(n)) for m, n in s['models'].most_common())}")
        print(f"  top tools: {', '.join(f'{t} x{c}' for t, c in s['tools'].most_common(6))}")
        print(f"  screenshots: {s['shots']}  subagents: {s['agents']}  re-read files: {', '.join(reread) or '-'}")


def read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def size(p):
    try:
        return Path(p).stat().st_size
    except OSError:
        return 0


def cmd_setup(days=30):
    cwd = Path.cwd()
    print(f"# Setup scan (folder: {cwd.name}). Tokens ~= characters / 4.\n")
    settings = [CLAUDE / "settings.json", CLAUDE / "settings.local.json",
                cwd / ".claude" / "settings.json", cwd / ".claude" / "settings.local.json"]
    print("## Plugins, skill switches, hooks")
    for p in settings:
        s = read_json(p)
        if not s:
            continue
        on = [n for n, v in (s.get("enabledPlugins") or {}).items() if v]
        off = [n for n, v in (s.get("skillOverrides") or {}).items() if v == "off"]
        hooks = {ev: len(v) for ev, v in (s.get("hooks") or {}).items()}
        print(f"- {p}: plugins on {on or '-'}; skills off {off or '-'}; hooks {hooks or '-'}")

    print("\n## MCP servers (names only)")
    cfg = read_json(HOME / ".claude.json")
    servers = {n: "user" for n in (cfg.get("mcpServers") or {})}
    for proj_path, pc in (cfg.get("projects") or {}).items():
        if Path(proj_path) == cwd:
            servers.update({n: "this project" for n in (pc.get("mcpServers") or {})})
    servers.update({n: ".mcp.json" for n in (read_json(cwd / ".mcp.json").get("mcpServers") or {})})
    _, _, _, _, used = scan(days)
    for n, where in sorted(servers.items()):
        print(f"- {n} ({where}): {used.get(n, 0)} calls in {days} days{'  <- unused' if not used.get(n) else ''}")
    other = [f"{n} x{c}" for n, c in used.most_common() if n not in servers]
    print(f"- also used (connectors / plugin servers, by tool prefix): {', '.join(other) or '-'}")

    print("\n## Skills (each adds its description to every session)")
    roots = [CLAUDE / "skills", cwd / ".claude" / "skills", CLAUDE / "plugins"]
    for r in roots:
        files = list(r.rglob("SKILL.md")) if r.exists() else []
        desc = 0
        for f in files:
            m = re.search(r"^description:\s*(.+)$", f.read_text(encoding="utf-8", errors="ignore"), re.M)
            desc += len(m.group(1)) if m else 0
        if files:
            note = " (installed plugins, enabled or not: only enabled ones load)" if r.name == "plugins" else ""
            print(f"- {r}: {len(files)} skills, ~{desc // 4} tokens of descriptions{note}")

    print("\n## Instruction + memory files loaded every session")
    loaded = [CLAUDE / "CLAUDE.md"] + [p / n for p in [cwd, *cwd.parents] for n in ("CLAUDE.md", "AGENTS.md")]
    for f in loaded:
        if size(f):
            imports = re.findall(r"^@(\S+)", f.read_text(encoding="utf-8", errors="ignore"), re.M)
            extra = sum(size(f.parent / i) for i in imports)
            print(f"- {f}: ~{size(f) // 4} tokens" + (f" + @imports ~{extra // 4}" if imports else ""))
    mem = PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", str(cwd)) / "memory" / "MEMORY.md"
    if size(mem):
        print(f"- {mem}: ~{size(mem) // 4} tokens (keep it one short line per memory file)")
    big = [(size(p), p) for p in cwd.glob("**/*log*.md") if size(p) > 60_000 and "archive" not in p.name]
    for b, p in sorted(big, reverse=True)[:5]:
        print(f"- growing log {p.relative_to(cwd)}: ~{b // 4} tokens if read whole -> archive old entries")
    tasks = list((CLAUDE / "scheduled-tasks").glob("*/SKILL.md"))
    print(f"\n## Scheduled tasks: {len(tasks)}" + "".join(f"\n- {t.parent.name}" for t in tasks))


def notify(title, text):
    try:
        if sys.platform == "win32":
            ps = ("Add-Type -AssemblyName System.Windows.Forms;$n=New-Object System.Windows.Forms.NotifyIcon;"
                  "$n.Icon=[System.Drawing.SystemIcons]::Information;$n.Visible=$true;"
                  f"$n.ShowBalloonTip(10000,'{title}','{text}','Info');Start-Sleep 11;$n.Dispose()").replace("\n", " ")
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps])
        elif sys.platform == "darwin":
            subprocess.run(["osascript", "-e", f'display notification "{text}" with title "{title}"'])
        elif shutil.which("notify-send"):
            subprocess.run(["notify-send", title, text])
    except OSError:
        pass
    print(f"[{title}] {text}")


def cmd_alarm(day_budget=6e6, session_budget=2.5e6, opus=0.6, run=False):
    day, _, _, sess, _ = scan(2)
    y = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    opus_y = sum(s["models"]["opus"] for s in sess.values() if s["day"] == y)
    heavy = [(s["tokens"], sid) for sid, s in sess.items() if s["day"] == y and s["tokens"] > session_budget]
    why = ([f"day {k(day[y])} > {k(day_budget)}"] if day[y] > day_budget else []) + \
          [f"session {sid[:8]} {k(n)}" for n, sid in sorted(heavy, reverse=True)] + \
          ([f"Opus {opus_y / day[y]:.0%}"] if day[y] > day_budget / 3 and opus_y / max(day[y], 1) > opus else [])
    log = CLAUDE / "token-alarm.log"
    with log.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M} {y}: {k(day[y])} {'OVER: ' + '; '.join(why) if why else 'ok'}\n")
    if not why:
        return print(f"{y}: {k(day[y])}, within budget")
    notify("Claude usage over budget", "; ".join(why)[:200])
    claude = shutil.which("claude")
    if run and claude:
        out = CLAUDE / f"token-audit-{y}.md"
        prompt = (f"Usage audit for {y}: {'; '.join(why)}. Run `python {Path(__file__).resolve()} usage --days 2` "
                  "and find WHY (tools called most, screenshots, re-read files, retries, subagents, model). Do not read "
                  f"whole transcripts. Write a one-page fix list to {out}. Change nothing else.")
        subprocess.run([claude, "-p", prompt, "--model", "sonnet"], cwd=HOME, timeout=1200)


def selftest():
    assert work_tokens({"input_tokens": 2, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 999,
                        "output_tokens": 5}) == 17
    assert k(1_500_000) == "1.50M" and k(2500) == "2K"
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:] or ["help"]
    num = lambda flag, default: float(a[a.index(flag) + 1]) if flag in a else default
    if a[0] == "usage":
        cmd_usage(int(num("--days", 30)))
    elif a[0] == "setup":
        cmd_setup(int(num("--days", 30)))
    elif a[0] == "alarm":
        cmd_alarm(num("--day", 6e6), num("--session", 2.5e6), num("--opus", 0.6), "--run" in a)
    elif a[0] == "selftest":
        selftest()
    else:
        print(__doc__)
