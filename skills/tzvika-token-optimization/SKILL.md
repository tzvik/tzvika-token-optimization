---
name: tzvika-token-optimization
description: Audit and slim down a Claude setup - where tokens go, what to turn off, per-project environments, context leaks, moving repeat work to scripts / cheaper models / better tools, and a usage alarm. Use when the user asks to cut token usage, find what eats their limits, optimize their Claude Code or Cowork setup, or runs /tzvika-token-optimization.
---

# Tzvika token optimization

Four stages, in order. Each stage first MEASURES and PROPOSES; change something only after the user says yes.
Never open `.env` files or anything holding keys, tokens or passwords. Back up a settings file before editing it.
Keep this run itself lean: use the script, never read transcripts into context, read pages as text.
Talk to the user in their language and in plain words; many users are not technical.

`audit.py` sits in this skill's `scripts/` folder. Run it with `python` (or `python3`); it only reads local files.

## Which mode am I in?
- **Claude Code** (CLI, desktop Code tab, IDE): `~/.claude/projects` exists -> full mode, all four stages.
- **Cowork / Claude app chat**: no access to `~/.claude` -> light mode (see the end). Say so in one line.

## Stage 1: audit (what costs what)
1. `python scripts/audit.py usage --days 30` -> per day, per model, per project, the 5 heaviest sessions and why
   (most-called tools, screenshots, re-read files, subagents).
2. `python scripts/audit.py setup` (run from the user's main project folder) -> plugins, skill switches, hooks,
   MCP servers with their call counts (unused ones are flagged), skill description load, CLAUDE.md/memory sizes,
   growing logs, scheduled tasks.
3. Fixed cost per session: ask the user to type `/context` (or use a usage tool if you have one) and read the
   breakdown: system tools, MCP tools, skills, memory files.
4. Show ONE table: item | tokens per session or per month | used in last 30 days? | recommendation
   (keep / turn off / turn off in this project only / move to script / cheaper model), biggest saving first.
   End with the top 3 actions and what each saves. Ask which to apply.
Common wins: unused MCP servers and plugins; account connectors nobody uses (the user turns those off in the
app's settings); hooks that inject text into every session; Opus doing mechanical work; screenshot-heavy browsing.

## Stage 2: environments and context leaks
1. From the stage-1 numbers, which servers, plugins and skills each project actually uses.
2. Propose per project: global (`~/.claude/settings.json`) vs project `.claude/settings.json` / `.mcp.json`;
   turn things off per project (`enabledPlugins`, `disabledMcpjsonServers`, `skillOverrides: {"name": "off"}`).
   Say which switches the user must flip in the app UI themselves (account connectors).
3. Context leaks: long or duplicated CLAUDE.md / AGENTS.md; memory index files that grew into status diaries
   (should be one short line per file, details inside the files); big `@imports`; logs that agents are told to
   read and that only grow (archive old entries, "read the tail only"); hooks with long text; contradicting rules.
4. Plan table: change | where | saves | risk, split into "safe now" and "needs your decision". Apply what is
   approved and show the fixed cost before/after.

## Stage 3: processes (last 30 days)
Find repeat work (stage-1 heavy sessions, activity logs, scheduled tasks). For each, the cheapest way that keeps quality:
- **Script, no model**: checks, reports, data pulls, "is X up yet". Run it from the OS scheduler (Windows Task
  Scheduler, cron, launchd). The script calls Claude only when it finds something that needs judgment:
  trigger, don't poll.
- **Timing**: heavy batch jobs at night / when the user isn't working, so they don't eat the interactive limits.
  Polling every few hours -> an event trigger, or less often if the data rarely changes.
- **Model**: Haiku = read and report. Sonnet = anything with a written procedure (skill, checklist, template).
  Opus = design, first run of a new flow, real decisions. Opus plans, Sonnet subagents execute.
- **Tools** (only ones the user has or can safely install; say what each costs):
  a scraper (e.g. Firecrawl) instead of browser + screenshots for public pages;
  a scripted browser with a saved signed-in profile (e.g. Playwright over CDP) for repeat flows, saving each
  working flow as a command list to replay; official CLIs (gh, gcloud, Google Workspace CLI, database CLIs)
  instead of a browser or a big MCP; reading pages as text instead of screenshots.
- **Skills**: repeat processes that deserve a written step list so the next run is short and can go to Sonnet.
Output: process | how often | today (model, tokens) | proposal | saving | quality risk. Build approved items one by
one, test each once.

## Stage 4: keep it that way
1. **Model routing rule**: a short file the user's setup reads every session (memory or CLAUDE.md pointer):
   script > Haiku > Sonnet > Opus; escalate when the same step failed twice, there is no written procedure,
   or a real decision is needed.
2. **Usage alarm**: schedule `python <abs path>/scripts/audit.py alarm --run` daily (e.g. 08:00). It costs zero
   tokens unless yesterday went over budget (defaults: 6M work tokens/day, 2.5M per session, Opus over 60%;
   tune with `--day`, `--session`, `--opus` from the stage-1 history: show which past days it would have caught).
   Over budget -> desktop notification + one Sonnet run that writes `~/.claude/token-audit-<date>.md`.
   Windows: `Register-ScheduledTask` with a daily trigger running `pythonw.exe "<path>\audit.py" alarm --run`.
   macOS/Linux: a crontab line `0 8 * * * python3 "<path>/audit.py" alarm --run`.
3. **Housekeeping**: archive growing logs automatically; keep memory indexes one line per file.
4. **Monthly re-check**: a monthly scheduled run of this skill on Sonnet, compared with last month.

## Light mode (Cowork / Claude app)
No transcripts or settings files here, so:
1. Ask the user to open Settings -> Usage and tell you (or screenshot) the limits and how full they are.
2. Go through their enabled connectors and skills together (Settings -> Connectors / Capabilities): which did they
   use in the last month? Suggest turning off the rest; each enabled connector adds its tools to every chat.
3. Their working folder: long instruction files, huge folders attached to every task, files re-uploaded each time.
4. Stage 3 advice as a checklist: repeat tasks -> a skill or a scheduled task, Sonnet for routine work, text over
   screenshots, one longer task instead of many small restarts.
5. Suggest installing Claude Code later for the full audit and the automatic alarm.
