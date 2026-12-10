# Tzvika token optimization

A Claude skill that finds where your tokens go and slims your setup down without hurting quality.

**Page with a simple install guide (Hebrew):** https://tzvik.github.io/tzvika-token-optimization/

## What it does
1. **Audit:** tokens per day, project and model; the heaviest sessions and why; connectors, plugins and skills you never use.
2. **Environments:** each project loads only what it needs; finds instruction and log files that bloat every session.
3. **Processes:** moves repeat work to zero-token scripts, cheaper models, or better tools.
4. **Keep it lean:** a daily usage alarm, rules for which model does what, and a monthly re-check.

It only reads local files, and asks before changing anything. It never opens `.env` files or keys.

## Install (Claude Code)
The easiest way is to paste this into Claude Code:
```
Install the Tzvika token optimization skill from https://github.com/tzvik/tzvika-token-optimization into my ~/.claude/skills folder (on Windows %USERPROFILE%\.claude\skills), then run it and explain everything to me in simple words.
```

Or as a plugin:
```
/plugin marketplace add tzvik/tzvika-token-optimization
/plugin install tzvika-token-optimization@tzvika-token-optimization
```
Or copy `skills/tzvika-token-optimization` into `~/.claude/skills/` by hand.

Run it with `/tzvika-token-optimization` from your main project folder.

## Cowork / Claude app
Upload [`tzvika-token-optimization-skill.zip`](tzvika-token-optimization-skill.zip) in Settings → Capabilities / Skills. In Cowork it runs a lighter version: connectors, skills and workspace review, plus advice.

## No install
[`prompts.md`](prompts.md) has the same four stages as paste-ready prompts.

## The measuring script
`skills/tzvika-token-optimization/scripts/audit.py` is plain Python with no dependencies. It runs on Windows, macOS and Linux:
`usage`, `setup`, `alarm`, `selftest`.

MIT license.

---
☕ Like it? [buymeacoffee.com/tzvik](https://buymeacoffee.com/tzvik)
