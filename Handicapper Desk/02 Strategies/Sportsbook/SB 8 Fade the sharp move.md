---
type: "strategy"
family: "sportsbook"
rank: 10
ranked: true
net_units: -21.54
flat_units: -21.54
roi: -6.05
win_rate: 43.8
bets: 356
avg_odds: 2.37
max_drawdown: 35.4
luck_low: -58.2
luck_high: 15.8
sharpe: -0.79
months_up: 3
first_half: 4.9
second_half: -26.4
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Fade the sharp move

Bets come from: two-year offers, best price at the app's US books.

- Net -21.5 units on 356 bets (-6.1%), flat-stake -21.5.
- Luck range -58.2 to +15.8 units.
- First half +4.9, second half -26.4; 3 of 19 months up.
- Worst drawdown 35.4 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [0.0, 0.0, -7.5, -17.2, -1.5, 10.6, 7.1, 9.6, 4.9, 0.9, -3.8, -6.8, -6.8, -6.8, -6.8, -11.4, -13.6, -21.5, -21.5]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
