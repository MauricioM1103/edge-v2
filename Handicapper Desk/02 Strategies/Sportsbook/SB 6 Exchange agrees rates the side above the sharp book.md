---
type: "strategy"
family: "sportsbook"
rank: 7
ranked: true
net_units: 10.66
flat_units: 10.66
roi: 0.47
win_rate: 54.0
bets: 2266
avg_odds: 1.96
max_drawdown: 37.4
luck_low: -67.8
luck_high: 94.5
sharpe: 0.35
months_up: 10
first_half: -2.7
second_half: 13.3
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Exchange agrees (rates the side above the sharp book)

Bets come from: two-year offers, best price at the app's US books.

- Net +10.7 units on 2266 bets (+0.5%), flat-stake +10.7.
- Luck range -67.8 to +94.5 units.
- First half -2.7, second half +13.3; 10 of 19 months up.
- Worst drawdown 37.4 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [-4.4, -14.2, -10.8, -1.7, -5.1, -4.5, -9.0, -7.0, -2.7, 10.8, 22.7, 11.7, 5.4, 0.6, 3.9, 3.8, 5.3, 14.3, 10.7]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
