---
type: "strategy"
family: "sportsbook"
rank: 8
ranked: true
net_units: -2.38
flat_units: -2.38
roi: -2.94
win_rate: 49.4
bets: 81
avg_odds: 1.96
max_drawdown: 11.9
luck_low: -17.7
luck_high: 13.0
sharpe: -1.45
months_up: 0
first_half: 0.0
second_half: -2.4
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Version-1 carry-over (only v1 picks logged before the month)

Bets come from: two-year offers, best price at the app's US books.

- Net -2.4 units on 81 bets (-2.9%), flat-stake -2.4.
- Luck range -17.7 to +13.0 units.
- First half +0.0, second half -2.4; 0 of 19 months up.
- Worst drawdown 11.9 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.2, -2.4]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
