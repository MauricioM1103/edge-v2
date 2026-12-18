---
type: "strategy"
family: "sportsbook"
rank: 3
ranked: true
net_units: 39.96
flat_units: 37.53
roi: 4.27
win_rate: 56.9
bets: 860
avg_odds: 1.85
max_drawdown: 13.2
luck_low: -11.6
luck_high: 92.3
sharpe: 1.59
months_up: 14
first_half: 26.8
second_half: 13.2
status: "not-proven"
holds_both_halves: true
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# The agent as it runs today, stake by confidence

Bets come from: two-year offers, best price at the app's US books.

- Net +40.0 units on 860 bets (+4.3%), flat-stake +37.5.
- Luck range -11.6 to +92.3 units.
- First half +26.8, second half +13.2; 14 of 19 months up.
- Worst drawdown 13.2 units.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [4.0, 6.9, 11.7, 17.2, 24.6, 30.0, 25.4, 26.3, 26.8, 27.2, 29.1, 32.4, 38.1, 32.7, 36.1, 30.9, 48.8, 41.1, 40.0]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
