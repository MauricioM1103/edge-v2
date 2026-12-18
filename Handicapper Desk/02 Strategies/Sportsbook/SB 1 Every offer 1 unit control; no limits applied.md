---
type: "strategy"
family: "sportsbook"
rank: 16
ranked: true
net_units: -653.45
flat_units: -653.45
roi: -3.59
win_rate: 49.0
bets: 18197
avg_odds: 2.1
max_drawdown: 655.7
luck_low: -747.1
luck_high: -562.1
sharpe: -4.84
months_up: 1
first_half: -325.2
second_half: -328.2
status: "not-proven"
holds_both_halves: false
run: "Sportsbook comparison"
tags: [sportsbook, backtest]
---

# Every offer, 1 unit (control; no limits applied)

Bets come from: two-year offers, best price at the app's US books.

- Net -653.4 units on 18197 bets (-3.6%), flat-stake -653.4.
- Luck range -747.1 to -562.1 units.
- First half -325.2, second half -328.2; 1 of 19 months up.
- Worst drawdown 655.7 units. The bankroll was lost at some point.

```chart
type: line
labels: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"]
series:
  - title: "cumulative units by test month"
    data: [-13.1, -24.4, -44.2, -142.3, -196.6, -288.4, -296.8, -317.3, -325.2, -357.3, -391.7, -410.8, -425.9, -443.9, -458.3, -520.7, -562.6, -654.8, -653.4]
tension: 0.1
width: 90%
```

Run: [[Sportsbook comparison]]. Desk: [[Dashboard]].
