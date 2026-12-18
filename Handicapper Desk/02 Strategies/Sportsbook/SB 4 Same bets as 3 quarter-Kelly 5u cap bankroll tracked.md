---
type: "strategy"
family: "sportsbook"
rank: 5
ranked: true
net_units: 21.8
flat_units: 55.06
roi: 4.09
win_rate: 45.6
bets: 1764
avg_odds: 2.53
max_drawdown: 15.9
luck_low: -10.5
luck_high: 53.6
sharpe: 1.75
months_up: 14
first_half: 16.2
second_half: 5.6
status: "not-proven"
holds_both_halves: true
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked

Bets come from: all-books rows, best price at any bookmaker (exchanges excluded; hockey totals at US-facing books only), 1.25-5.00.

- Net +21.8 units on 1764 bets (+4.1%), flat-stake +55.1.
- Luck range -10.5 to +53.6 units.
- First half +16.2, second half +5.6; 14 of 19 months up.
- Worst drawdown 15.9 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [1.3, 3.0, -0.6, -0.1, 5.0, 5.4, 8.6, 14.5, 16.2, 18.5, 17.0, 15.1, 20.6, 23.0, 21.5, 22.8, 18.3, 19.0, 21.8]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
