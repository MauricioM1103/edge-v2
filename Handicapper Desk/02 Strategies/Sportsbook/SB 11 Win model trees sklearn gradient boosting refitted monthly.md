---
type: "strategy"
family: "sportsbook"
rank: 15
ranked: true
net_units: -145.24
flat_units: -145.24
roi: -4.36
win_rate: 39.8
bets: 3330
avg_odds: 2.66
max_drawdown: 159.7
luck_low: -268.4
luck_high: -24.4
sharpe: -2.24
months_up: 7
first_half: -56.5
second_half: -88.8
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Win model, trees (sklearn gradient boosting, refitted monthly)

Bets come from: two-year offers, best price at the app's US books.

- Net -145.2 units on 3330 bets (-4.4%), flat-stake -145.2.
- Luck range -268.4 to -24.4 units.
- First half -56.5, second half -88.8; 7 of 19 months up.
- Worst drawdown 159.7 units. The bankroll was lost at some point.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [-10.6, -9.9, -8.0, -32.9, -40.3, -69.3, -46.7, -32.1, -56.5, -76.9, -84.6, -97.2, -84.9, -103.5, -102.6, -124.8, -130.0, -151.5, -145.2]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
