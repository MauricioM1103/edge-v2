---
type: "strategy"
family: "sportsbook"
rank: 12
ranked: true
net_units: -36.09
flat_units: -36.09
roi: -2.02
win_rate: 48.4
bets: 1790
avg_odds: 2.16
max_drawdown: 77.1
luck_low: -123.7
luck_high: 51.2
sharpe: -0.54
months_up: 11
first_half: -29.9
second_half: -6.2
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [strategy, sportsbook]
---

# Win model, simple (logistic, refitted monthly)

Bets come from: two-year offers, best price at the app's US books.

- Net -36.1 units on 1790 bets (-2.0%), flat-stake -36.1.
- Luck range -123.7 to +51.2 units.
- First half -29.9, second half -6.2; 11 of 19 months up.
- Worst drawdown 77.1 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [0.3, -1.3, 35.3, -0.4, 7.2, -22.8, -31.8, -24.6, -29.9, -24.3, -22.1, -18.3, -16.3, -20.8, -20.4, -37.5, -26.9, -37.0, -36.1]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
