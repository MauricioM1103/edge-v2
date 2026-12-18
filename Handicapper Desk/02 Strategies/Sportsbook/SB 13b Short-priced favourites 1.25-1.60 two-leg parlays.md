---
type: "strategy"
family: "sportsbook"
rank: 13
ranked: true
net_units: -39.71
flat_units: -39.71
roi: -3.46
win_rate: 46.3
bets: 1148
avg_odds: 2.13
max_drawdown: 60.3
luck_low: -98.5
luck_high: 17.0
sharpe: -1.13
months_up: 8
first_half: -30.3
second_half: -9.4
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Short-priced favourites 1.25-1.60, two-leg parlays

Bets come from: two-year offers, best price at the app's US books.

- Net -39.7 units on 1148 bets (-3.5%), flat-stake -39.7.
- Luck range -98.5 to +17.0 units.
- First half -30.3, second half -9.4; 8 of 19 months up.
- Worst drawdown 60.3 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [-6.5, -4.5, -7.8, 8.9, -9.6, -6.4, -20.8, -26.5, -30.3, -34.4, -35.4, -31.0, -33.1, -32.2, -43.2, -35.8, -44.1, -40.3, -39.7]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
