# סדרת פרומפטים לאופטימיזציה של העבודה ב-Claude Code

4 פרומפטים שמריצים לפי הסדר, כל אחד בשיחה חדשה בתיקיית הפרויקט הראשית שלך (Claude Code בדסקטופ או בטרמינל).
כל פרומפט קודם בודק ומציג המלצות, ומשנה רק אחרי שאישרת. העתק את הבלוק כמו שהוא.

| # | מה זה עושה | מתי |
|---|---|---|
| 1 | בדיקת מצב: מה צורך הכי הרבה טוקנים, מה אפשר לכבות, איפה זולגים | ראשון, פעם אחת |
| 2 | סביבות עבודה: כל פרויקט טוען רק את מה שהוא צריך, ובלי עודף קונטקסט | אחרי 1 |
| 3 | תהליכים: מה עובר לסקריפט, לתזמון, למודל זול יותר או לכלי מתאים יותר | אחרי 2 |
| 4 | שמירה על המצב: כללי מודל, התראה אוטומטית על חריגה, בדיקה חודשית | אחרון |

טיפ: הרץ את 1–3 על Sonnet. הם לא דורשים את המודל הכי חזק, וזה כבר חוסך.

---

## פרומפט 1: בדיקת מצב (מה צורך, מה לכבות, איפה זולג)

```
Run a token-usage audit of my Claude Code setup, like a "doctor" check. READ-ONLY: change nothing,
never open .env files or anything holding keys or passwords.

1. Fixed cost per session: measure what every new session loads before I type anything
   (use /context or a usage tool if you have one; otherwise estimate from file sizes).
   Break it down: system tools, MCP/connector tools, skills list, plugins, hooks that inject text
   (SessionStart etc.), CLAUDE.md files (global + project + every @import), memory files.
2. Real usage: sum token usage per day and per session for the last 30 days from the local transcripts
   (~/.claude/projects/*/*.jsonl, including subagent files; dedupe by requestId; count input +
   cache_creation + output). Do it with ONE script that prints totals; never read transcripts into
   context. Also show the share per model (Opus / Sonnet / Haiku).
3. Top 5 heaviest sessions: from the same script, what they used (most-called tools, number of
   screenshots, repeated reads of the same file, retries, subagents, model).
4. Scheduled tasks / loops / recurring jobs: how often each runs, which model, and roughly what it costs.
5. What I don't use: connectors, MCP servers, plugins and skills with zero (or almost zero) calls in the
   last 30 days, and the tokens each costs per session.

Output one table: item | tokens per session or per month | used in last 30 days? | recommendation
(keep / turn off / turn off here only / move to script / cheaper model). Sort by savings, biggest first.
End with the top 3 actions and how much each saves. Then ask which ones to apply.
```

---

## פרומפט 2: סביבות עבודה נפרדות ודליפות קונטקסט

```
Goal: each project or folder loads only the tools and context it actually needs.
Read-only until I approve; back up every settings file before you edit it.

1. List my projects / main working folders and, from the transcripts of the last 30 days, which
   connectors, MCP servers, skills and plugins each one actually used.
2. Propose a setup per project: what stays global (~/.claude/settings.json), what moves to a project
   .claude/settings.json or .mcp.json, and what gets turned off per project (enabled/disabled MCP
   servers, enabledPlugins, skill overrides). If my app supports saved environments or presets, use those.
   Tell me which changes I have to make myself in the app's UI (e.g. account-level connectors).
3. Find context leaks that make results worse or more expensive:
   - CLAUDE.md / AGENTS.md / memory index files that are long, duplicated, or full of status diaries
     instead of rules (a memory index should be one short line per file).
   - @imports that pull in big files.
   - Logs or journals that agents are told to read and that only grow (suggest archiving + "read the tail").
   - Project folders that point at too many other folders, or instructions that contradict each other.
   - Hooks that inject long text into every session.
4. Give me a plan: change | where | saves | risk. Group it as "safe now" and "needs my decision".
Apply only what I approve, then show me the before/after size of the per-session fixed cost.
```

---

## פרומפט 3: לייעל את התהליכים מהחודש האחרון

```
Look at what I actually did with you in the last 30 days (activity logs, transcripts via a summary
script, scheduled tasks) and find the repeat work. Read-only until I approve.

For every recurring task or process, decide the cheapest way to do it WITHOUT losing quality:
1. Script, no model: anything mechanical (checks, reports, data pulls, "is X up", format/copy jobs).
   Run it from the OS scheduler (Windows Task Scheduler / cron / launchd). The script calls Claude only
   when it finds something that needs judgment ("trigger, don't poll").
2. Better timing: heavy batch jobs at night or when I'm not working, so they don't compete with my
   interactive usage limits; polling every N hours -> event trigger, or less often if the data rarely changes.
3. Cheaper model: Haiku for read-and-report, Sonnet for anything with a written procedure (skill,
   checklist, template), Opus only for design, new flows and real decisions. Opus plans and hands
   execution to Sonnet subagents.
4. Better tools: check what I have installed and suggest where a tool beats the current way, for example:
   - a scraping tool (e.g. Firecrawl) instead of a browser + screenshots, for public pages;
   - a scripted browser with a saved, signed-in profile (e.g. Playwright over CDP) instead of
     screenshot-driven clicking, for flows I repeat; save each working flow so it can be replayed;
   - an official CLI (gh, gcloud, a Google Workspace CLI, a database CLI) instead of a browser or a big MCP;
   - reading pages as text instead of screenshots or accessibility trees.
   Only suggest tools I have or can install safely; say what each one costs.
5. Skills: which repeat processes deserve a skill (a written step list) so the next run is short and
   can go to Sonnet.

Output a table: process | how often | today (model, tokens, time) | proposal | expected saving | quality
risk. Then ask which to build. Build the approved ones one by one, test each once, and show me the result.
```

---

## פרומפט 4: לשמור על זה לאורך זמן

```
Make the optimizations stick. Propose first, build after I approve.

1. Model routing: write a short rule file (in my memory / CLAUDE.md, wherever my setup reads it at the
   start of every session) that says which tier does what: script > Haiku > Sonnet > Opus, when to
   escalate (same step failed twice, no written procedure, a real decision), and "Opus plans, Sonnet
   executes". Add a one-line pointer in the file that every session reads.
2. Usage alarm: a small daily script (OS scheduler, zero tokens) that sums yesterday's usage from the
   local transcripts and, only when it is over budget (total per day, any single session, or too much
   Opus), notifies me and starts ONE cheap-model run that finds the cause and writes a one-page fix list.
   Suggest budgets from my last 30 days (flag the heaviest days that it would have caught).
3. Housekeeping: keep growing logs small automatically (archive old entries) and keep the memory index
   one line per file.
4. A monthly re-run of prompt 1 (scheduled, cheap model), compared with last month.
Test everything once and tell me where the reports and logs are.
```

---

**הערות**
- הפרומפטים באנגלית כי Claude מדייק בהם יותר עם שמות של קבצים והגדרות; התשובות יכולות להיות בעברית: תוסיף "Answer in Hebrew".
- כיבוי קונקטורים ברמת החשבון (למשל ב-claude.ai) נעשה בממשק של האפליקציה; Claude יגיד לך מה לכבות שם.
- שום פרומפט לא מוחק כלום ולא נוגע במפתחות. אם משהו נראה לך מוגזם, תגיד "only the safe ones".
