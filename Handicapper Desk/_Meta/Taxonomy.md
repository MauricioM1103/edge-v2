---
type: meta
updated: 2026-12-17
tags: [meta, taxonomy]
---

# Taxonomy

The fields and tags the live tables depend on. Change a name here and in `tools/vault_paths.py` together, or the tables go blank.

## type

| type | lives in | made by |
|---|---|---|
| `dashboard`, `desk` | 01 Desk | script, hand |
| `strategy` | 02 Strategies | script, or the Strategy template for a new idea |
| `backtest` | 03 Backtests | script |
| `research` | 04 Research | hand: the standing write-ups |
| `insight` | 04 Research/Notes | hand: one question or finding per note |
| `model` | 05 Models | hand |
| `journal` | 06 Journal | hand |
| `results` | 07 Results | script |
| `drawing` | 04 Research/Drawings | hand, in Excalidraw |
| `meta`, `agent` | _Meta | hand |

## family

`market-making` or `sportsbook`. On every strategy, backtest, model and insight. A backtest of betting on Kalshi order flow is `order-flow`.

## status

On a strategy:

| status | meaning |
|---|---|
| `idea` | written down, not tested |
| `testing` | in the current run, numbers not final |
| `tested` | has numbers from a run |
| `candidate` | positive, and its luck range stays above zero |
| `not-proven` | tested; the luck range includes a loss |
| `retired` | dropped, with the reason in the note; lives in 08 Archive |

On an insight: `open`, `partly-answered`, `settled`. With `confidence`: `low`, `medium`, `high`.

## Links between notes

| field | on | points to |
|---|---|---|
| `model` | market-making strategy | the note in 05 Models, written as a quoted link |
| `run` | strategy | the name of the note in 03 Backtests |
| `source` | insight | the note the question came from |
| `best` | backtest | the leading approach, as plain text (a note name for market making, the approach's description for sportsbook) |

Every strategy, run and model also ends with a link back to [[Dashboard]].

## Numbers on a strategy

Market making: `net_units` (queue model), `net_units_strict`, `net_units_generous`, `fee_units`, `cents_per_100`, `fill_rate`, `win_rate`, `max_drawdown`, `avg_inventory`, `turnover`, `sharpe`, `games`, `earlier_half_units`, `rank`, plus `as_form` (the one-line description) and `extends_reference_repo`. Meanings are in [[Queue position and fills]] and [[Kalshi fees]].

Sportsbook: `net_units`, `flat_units`, `roi`, `win_rate`, `bets`, `avg_odds`, `max_drawdown`, `luck_low`, `luck_high`, `sharpe`, `months_up`, `first_half`, `second_half`, `holds_both_halves`, `ranked`, `rank`.

One unit is $15 everywhere.

## Tags

Kept few. Kind: `strategy`, `backtest`, `research`, `insight`, `model`, `journal`, `results`, `desk`, `meta`, `agent`. Family: `market-making`, `sportsbook`. Topic, only where it helps a search: `reference-repo`, `fees`, `fills`, `queue`, `sharp-price`, `seasons`, `findings`, `limitations`, `recommendation`, `risk`, `method`, `past-versions`, and on desk and meta notes `dashboard`, `focus`, `brief`, `guide`, `taxonomy`, `maintenance`; `excalidraw` on drawings.

Names: a note's name is its title in plain words. No two notes share a name, because links go by name.

Guide: [[How to work at this desk]].
