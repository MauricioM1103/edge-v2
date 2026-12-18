---
type: "strategy"
family: "sportsbook"
rank: 6
ranked: true
net_units: 15.97
flat_units: 15.97
roi: 4.6
win_rate: 32.6
bets: 347
avg_odds: 3.48
max_drawdown: 21.9
luck_low: -28.7
luck_high: 60.7
sharpe: 0.46
months_up: 10
first_half: 23.1
second_half: -7.1
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Consensus of all books as the fair price

Bets come from: all-books rows, best price at any bookmaker (exchanges excluded; hockey totals at US-facing books only), 1.25-5.00.

- Net +16.0 units on 347 bets (+4.6%), flat-stake +16.0.
- Luck range -28.7 to +60.7 units.
- First half +23.1, second half -7.1; 10 of 19 months up.
- Worst drawdown 21.9 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [-0.2, 4.5, 4.8, -16.9, 2.6, 7.7, 17.6, 23.7, 23.1, 19.1, 23.0, 23.7, 23.7, 23.7, 25.2, 21.9, 20.0, 12.1, 16.0]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
