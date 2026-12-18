---
type: "strategy"
family: "sportsbook"
rank: 9
ranked: true
net_units: -4.22
flat_units: -4.22
roi: -1.17
win_rate: 46.8
bets: 361
avg_odds: 2.34
max_drawdown: 26.0
luck_low: -41.5
luck_high: 32.8
sharpe: -0.19
months_up: 6
first_half: 6.0
second_half: -10.2
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [strategy, sportsbook]
---

# Follow the sharp move

Bets come from: two-year offers, best price at the app's US books.

- Net -4.2 units on 361 bets (-1.2%), flat-stake -4.2.
- Luck range -41.5 to +32.8 units.
- First half +6.0, second half -10.2; 6 of 19 months up.
- Worst drawdown 26.0 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [0.0, 0.0, 12.7, 14.5, 14.0, 4.9, 7.6, 4.3, 6.0, 10.8, 10.4, 6.2, 6.2, 6.2, 6.2, -6.7, -4.2, -4.2, -4.2]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
