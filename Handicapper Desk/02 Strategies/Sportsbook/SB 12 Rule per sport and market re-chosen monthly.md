---
type: "strategy"
family: "sportsbook"
rank: 14
ranked: true
net_units: -55.02
flat_units: -55.02
roi: -1.86
win_rate: 48.0
bets: 2961
avg_odds: 2.17
max_drawdown: 139.2
luck_low: -159.6
luck_high: 53.4
sharpe: -0.63
months_up: 9
first_half: -67.7
second_half: 12.7
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Rule per sport and market, re-chosen monthly

Bets come from: wide offers (1.08-5.00).

- Net -55.0 units on 2961 bets (-1.9%), flat-stake -55.0.
- Luck range -159.6 to +53.4 units.
- First half -67.7, second half +12.7; 9 of 19 months up.
- Worst drawdown 139.2 units. The bankroll was lost at some point.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [-3.1, 7.8, 15.6, 3.9, -23.9, -70.8, -85.8, -81.0, -67.7, -84.3, -78.5, -108.2, -108.7, -113.5, -104.0, -84.6, -44.7, -62.1, -55.0]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
