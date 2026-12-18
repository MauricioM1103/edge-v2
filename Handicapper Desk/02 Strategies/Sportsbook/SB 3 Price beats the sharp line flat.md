---
type: "strategy"
family: "sportsbook"
rank: 2
ranked: true
net_units: 51.61
flat_units: 51.61
roi: 2.91
win_rate: 45.6
bets: 1771
avg_odds: 2.53
max_drawdown: 52.6
luck_low: -39.1
luck_high: 142.1
sharpe: 1.1
months_up: 13
first_half: 64.5
second_half: -12.9
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Price beats the sharp line, flat

Bets come from: all-books rows, best price at any bookmaker (exchanges excluded; hockey totals at US-facing books only), 1.25-5.00.

- Net +51.6 units on 1771 bets (+2.9%), flat-stake +51.6.
- Luck range -39.1 to +142.1 units.
- First half +64.5, second half -12.9; 13 of 19 months up.
- Worst drawdown 52.6 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [5.2, 11.7, 15.0, 19.3, 40.0, 46.5, 57.8, 74.7, 64.5, 71.7, 70.1, 61.8, 75.3, 81.7, 87.2, 71.1, 50.8, 44.6, 51.6]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
