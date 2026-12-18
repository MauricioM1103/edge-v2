---
type: "strategy"
family: "sportsbook"
rank: 4
ranked: true
net_units: 39.93
flat_units: 47.4
roi: 3.92
win_rate: 42.7
bets: 920
avg_odds: 2.74
max_drawdown: 32.3
luck_low: -39.8
luck_high: 119.0
sharpe: 1.03
months_up: 12
first_half: 52.1
second_half: -12.1
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Ensemble: two or more leading approaches agree

Bets come from: lowest price quoted by the agreeing approaches.

- Net +39.9 units on 920 bets (+3.9%), flat-stake +47.4.
- Luck range -39.8 to +119.0 units.
- First half +52.1, second half -12.1; 12 of 19 months up.
- Worst drawdown 32.3 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [2.2, 6.4, 5.6, -8.0, 13.2, 21.1, 28.3, 51.0, 52.1, 49.1, 49.8, 50.6, 53.3, 51.7, 51.2, 36.9, 37.4, 37.0, 39.9]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
