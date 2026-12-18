---
type: "strategy"
family: "sportsbook"
rank: 1
ranked: true
net_units: 70.43
flat_units: 70.43
roi: 3.08
win_rate: 42.8
bets: 2287
avg_odds: 2.59
max_drawdown: 43.3
luck_low: -35.8
luck_high: 179.5
sharpe: 0.93
months_up: 10
first_half: 87.3
second_half: -16.9
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Lagging book (one price well above the others' middle)

Bets come from: all-books rows, best price at any bookmaker (exchanges excluded; hockey totals at US-facing books only), 1.25-5.00.

- Net +70.4 units on 2287 bets (+3.1%), flat-stake +70.4.
- Luck range -35.8 to +179.5 units.
- First half +87.3, second half -16.9; 10 of 19 months up.
- Worst drawdown 43.3 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [15.4, 13.9, 21.5, 18.4, 51.6, 26.0, 82.3, 86.1, 87.3, 83.3, 66.6, 70.2, 70.2, 69.2, 68.0, 60.2, 64.8, 66.5, 70.4]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
