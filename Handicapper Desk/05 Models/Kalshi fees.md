---
type: model
family: market-making
summary: "What Kalshi charges per fill, and why it eats a one-cent spread"
code: "backtest/mm.py"
tags: [model, market-making, fees]
---

# Kalshi fees

```
maker fee = 0.0175 * contracts * P * (1 - P)     rounded up to the cent, per fill
taker fee = 0.07   * contracts * P * (1 - P)     paid when a position is closed at the market
```

`P` is the price in dollars. The fee is largest at 50c and shrinks toward 0 and 1.

- A 10-contract round trip at 50c costs about one cent per contract in maker fees. The spread is one cent in 97% of pre-game minutes. That is why every method that quotes both sides of one market ends at or below zero.
- The replay rounds up once per fill per minute. Kalshi carries the remainder across an order's fills, so partly filled orders are charged slightly too much here.
- One unit is $15.

Desk: [[Dashboard]]. See [[Findings]] and [[Limitations]].
