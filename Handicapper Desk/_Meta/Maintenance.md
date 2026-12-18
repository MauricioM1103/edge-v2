---
type: meta
updated: 2026-12-17
tags: [meta, maintenance]
---

# Maintenance

## What a script writes

Do not edit these by hand. The next run replaces them.

| notes | written by | from |
|---|---|---|
| 02 Strategies/Market Making, the market-making run in 03 Backtests, [[Ranking]], [[Dashboard]] | `python tools/mm_vault.py` | `tools/mm_run.py` results |
| 02 Strategies/Sportsbook, [[Sportsbook comparison]] | `python tools/sb15_vault.py` | `tools/sb15_run.py` results |
| [[Sportsbook by season]] | `python tools/sb_seasons_vault.py` | `tools/sb_seasons_run.py` results |

Obsidian's settings (`.obsidian`) are in git: the note templates' commands, the daily-note setup and each plugin's options. The plugins' program files are not; on a fresh copy, turn on community plugins and Obsidian fetches the seven listed in `community-plugins.json`. Journalit's account settings and whatever it writes under 06 Journal/Journalit stay off git.

Everything else is kept by hand and is never touched by a script. Folder names live in one place, `tools/vault_paths.py`. `python tests/test_vault.py` checks the folders, the fields and every link.

## After a new run

1. Run the writer for that family.
2. Run `python tests/test_vault.py`. A broken link or a tested strategy without a model shows up here. The writer leaves `model` empty when it does not recognise a strategy's description.
3. If a new strategy has no model note, add its wording to `model_for` in `tools/vault_paths.py`, or write the model note.
4. Update [[Findings]] and [[Recommendation]] by hand if the picture changed, and say what changed.
5. Tick off [[Active Focus]].

## How agents should keep this desk

These are recommendations. No agent runs here on its own yet; each brief is a set of instructions to hand to one.

- **One job per agent, with a fence.** Each brief says what the agent reads, what it may write and what it must leave alone. An agent that may write anywhere will sooner or later overwrite a script's note.
- **Agents propose, a person decides.** A status change to `candidate` or `retired`, and any edit to [[Recommendation]], goes in as a proposal in the journal or an insight note first.
- **Numbers come from the scripts, never from an agent's arithmetic.** An agent that wants a new number adds it to the run and the writer, then reruns.
- **Every claim carries its run.** A sentence with a number links the note in 03 Backtests it came from.
- **Run the vault test after every change.**
- **Growth.** A new sport or market type is a new `family` value and a subfolder of 02 Strategies, added to [[Taxonomy]] and `tools/vault_paths.py` first. A second run of the same kind gets its own dated note in 03 Backtests; the old one stays.
- **Worth adding next:** a weekly review note written by the [[Desk Analyst]]; a note in 07 Results that charts the leading approaches' equity curves together; a check that flags an insight left `open` for more than 30 days.

Briefs: [[Desk Analyst]], [[Risk Clerk]], [[Edge Hunter]], [[Playbook Writer]]. Guide: [[How to work at this desk]].
