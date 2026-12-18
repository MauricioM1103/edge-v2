---
type: backtest
family: sportsbook
date: 2026-12-17
games: 
best: "The agent as it runs today, stake by confidence"
best_net_units: 51.18
tags: [backtest, sportsbook, seasons]
---

# Sportsbook by season

The approaches of [[Sportsbook comparison]], judged a season at a time instead of a month at a time. Saved odds history: 2023-10-10 to 2026-12-06, 26,070 offers, six sports. Code: `backtest/sb_seasons.py`, `tools/sb_seasons_run.py`.

**5 seasons a sport and 5 cycles were asked for. The saved history holds 17 tested sport-seasons (one or two a sport) and 3 tested cycles.** Older odds have to be bought; the code uses whatever is on disk.

## Rules

- A season is the regular season and the playoffs (ESPN's season calendar). Preseason, spring training and off-season games are dropped. The Premier League feed holds league matches only.
- A sport's season is bet with what was known from that sport's earlier seasons. Settings are chosen at the season boundary.
- A sport's first season on disk has nothing before it: history only, shown with an asterisk, not ranked.
- One bet a game and market, 5 units a bet, 25 units a day per sport, $15 a unit.

## Seasons on disk

| sport | season | regular season starts | playoffs end | games on disk | offers |  | role |
|---|---|---|---|---|---|---|---|
| NFL | 2023 | 2023-09-07 | 2024-02-15 | 2023-10-12 to 2024-01-07 | 542 | part | history only |
| NFL | 2024 | 2024-09-05 | 2025-02-15 | 2024-12-12 to 2025-02-09 | 220 | part | tested |
| NFL | 2025 | 2025-09-04 | 2026-02-12 | 2025-09-04 to 2026-02-08 | 872 | whole | tested |
| NFL | 2026 | 2026-09-06 | 2027-02-16 | 2026-09-10 to 2026-12-03 | 552 | part | tested |
| College football | 2023 | 2023-08-26 | 2024-01-10 | 2023-10-14 to 2023-12-30 | 989 | part | history only |
| College football | 2024 | 2024-08-24 | 2025-01-22 | 2024-12-14 to 2024-12-28 | 12 | part | tested |
| College football | 2025 | 2025-08-23 | 2026-01-21 | 2025-08-23 to 2025-12-27 | 1577 | whole | tested |
| College football | 2026 | 2026-08-22 | 2027-01-28 | 2026-08-29 to 2026-12-05 | 1858 | part | tested |
| NBA | 2023-24 | 2023-10-24 | 2024-06-21 | 2023-10-24 to 2024-01-08 | 758 | part | history only |
| NBA | 2024-25 | 2024-10-22 | 2025-06-27 | 2024-12-15 to 2025-06-13 | 739 | part | tested |
| NBA | 2025-26 | 2025-10-21 | 2026-06-27 | 2025-10-22 to 2026-06-08 | 1493 | whole | tested |
| NBA | 2026-27 | 2026-10-20 | 2027-06-26 | 2026-10-20 to 2026-12-01 | 484 | part | tested |
| NHL | 2023-24 | 2023-10-09 | 2024-06-27 | 2023-10-10 to 2024-01-08 | 1566 | part | history only |
| NHL | 2024-25 | 2024-10-04 | 2025-07-01 | 2024-12-15 to 2025-06-17 | 1201 | part | tested |
| NHL | 2025-26 | 2025-10-07 | 2026-07-01 | 2025-10-07 to 2026-06-04 | 2679 | whole | tested |
| NHL | 2026-27 | 2026-09-28 | 2027-07-01 | 2026-09-30 to 2026-12-01 | 1185 | part | tested |
| MLB | 2023 | 2023-03-30 | 2023-11-07 | 2023-10-10 to 2023-11-01 | 62 | part | history only |
| MLB | 2025 | 2025-03-26 | 2025-12-11 | 2025-03-29 to 2025-11-01 | 3808 | whole | tested |
| MLB | 2026 | 2026-03-25 | 2026-11-12 | 2026-03-28 to 2026-10-28 | 3294 | whole | tested |
| Premier League | 2023-24 | 2023-06-01 | 2024-06-01 | 2023-10-21 to 2023-12-31 | 296 | part | history only |
| Premier League | 2024-25 | 2024-06-01 | 2025-06-01 | 2024-12-14 to 2025-05-11 | 493 | part | tested |
| Premier League | 2025-26 | 2025-06-01 | 2026-06-01 | 2025-08-16 to 2026-05-10 | 967 | whole | tested |
| Premier League | 2026-27 | 2026-06-01 | 2027-06-01 | 2026-08-22 to 2026-12-06 | 419 | part | tested |

## All tested sport-seasons, ranked by net units

| # | approach | net units | luck range | bets | return | seasons up | by sport |
|---|---|---|---|---|---|---|---|
| 1 | The agent as it runs today, stake by confidence | +51.2 | -3 to +106 | 1079 | +4.4% | 11/17 | NFL -4.8, College football +9.9, NBA +9.0, NHL +30.3, MLB +9.0, Premier League -2.3 |
| 2 | Price beats the sharp line, flat | +47.2 | -56 to +146 | 2165 | +2.2% | 10/17 | NFL +17.4, College football -6.3, NBA +25.8, NHL +0.7, MLB +41.5, Premier League -31.9 |
| 3 | Ensemble: two or more leading approaches agree | +32.9 | -37 to +104 | 764 | +4.0% | 7/17 | NFL -2.3, College football +5.2, NBA +8.2, NHL +15.3, MLB +3.5, Premier League +3.0 |
| 4 | Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | +15.6 | -18 to +50 | 2155 | +2.8% | 7/17 | NFL +4.4, College football +3.4, NBA +12.8, NHL -8.1, MLB +9.5, Premier League -6.2 |
| 5 | Follow the sharp move | -5.9 | -48 to +35 | 478 | -1.2% | 7/17 | NFL +4.2, College football +2.4, NBA +2.3, NHL +0.0, MLB +1.5, Premier League -16.3 |
| 6 | Fade the sharp move | -12.9 | -58 to +33 | 463 | -2.8% | 4/17 | NFL -16.3, College football -5.7, NBA -2.0, NHL +0.0, MLB -1.4, Premier League +12.4 |
| 7 | Consensus of all books as the fair price | -22.6 | -110 to +67 | 1279 | -1.8% | 9/17 | NFL +11.4, College football +0.4, NBA +3.2, NHL -21.1, MLB -23.2, Premier League +6.8 |
| 8 | Short-priced favourites 1.25-1.60, two-leg parlays | -26.8 | -88 to +36 | 1279 | -2.1% | 6/17 | NFL +10.3, College football -10.5, NBA -15.7, NHL -27.6, MLB +14.5, Premier League +2.2 |
| 9 | Short-priced favourites 1.25-1.60, singles | -41.3 | -107 to +21 | 3113 | -1.3% | 4/17 | NFL -2.4, College football -11.1, NBA -28.1, NHL -21.4, MLB +19.1, Premier League +2.6 |
| 10 | Exchange agrees (rates the side above the sharp book) | -51.5 | -120 to +15 | 1632 | -3.2% | 5/17 | NFL -14.4, College football -2.9, NBA -17.9, NHL +2.3, MLB -20.4, Premier League +1.8 |
| 11 | Lagging book (one price well above the others' middle) | -60.4 | -195 to +84 | 4152 | -1.5% | 7/17 | NFL -0.3, College football -22.9, NBA -9.8, NHL -28.0, MLB -50.6, Premier League +51.2 |
| 12 | Win model, simple (logistic) | -90.4 | -200 to +23 | 3676 | -2.5% | 5/17 | NFL -19.4, College football -16.0, NBA -21.9, NHL -26.9, MLB -1.3, Premier League -4.9 |
| 13 | Win model, trees (gradient boosting) | -202.7 | -338 to -67 | 4704 | -4.3% | 5/17 | NFL +4.0, College football -51.0, NBA -66.2, NHL -59.5, MLB -56.5, Premier League +26.5 |
| - | Price beats the sharp line, US-facing books only, flat | +29.3 | -27 to +88 | 678 | +4.3% | 9/17 | NFL +8.1, College football -6.2, NBA +13.5, NHL -2.7, MLB +21.1, Premier League -4.5 |
| - | Lagging book, US-facing books only | -54.6 | -150 to +41 | 2163 | -2.5% | 10/17 | NFL -7.5, College football -32.4, NBA +10.8, NHL -17.9, MLB -20.4, Premier League +12.8 |
| - | Every offer, 1 unit (control; no limits applied) | -766.2 | -868 to -667 | 21853 | -3.5% | 2/17 | NFL -49.1, College football -147.2, NBA -105.5, NHL -177.1, MLB -261.0, Premier League -26.4 |

Rows without a rank are references (US-facing books only, and the bet-everything control).

## NFL

| approach | 2023 * | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| Price beats the sharp line, flat | +5.6 (78) | -2.5 (25) | +19.4 (108) | +0.6 (81) |
| Consensus of all books as the fair price | +0.1 (19) | -5.5 (22) | +14.6 (62) | +2.3 (44) |
| Short-priced favourites 1.25-1.60, two-leg parlays | -0.1 (22) | +0.3 (11) | +7.5 (39) | +2.5 (33) |
| Price beats the sharp line, US-facing books only, flat | +7.2 (28) | -4.4 (11) | +6.4 (25) | +6.1 (18) |
| Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | -0.5 (78) | -1.8 (25) | +6.6 (108) | -0.4 (80) |
| Follow the sharp move | -2.1 (8) | +2.8 (9) | +1.1 (17) | +0.3 (19) |
| Win model, trees (gradient boosting) | no bets | -4.0 (80) | +9.0 (307) | -1.0 (188) |
| Lagging book (one price well above the others' middle) | +7.8 (44) | -6.9 (56) | +10.7 (85) | -4.1 (79) |
| Ensemble: two or more leading approaches agree | no bets | -3.0 (20) | +2.0 (160) | -1.3 (65) |
| Short-priced favourites 1.25-1.60, singles | -4.8 (75) | +3.8 (30) | -4.4 (120) | -1.8 (91) |
| The agent as it runs today, stake by confidence | +5.2 (24) | -2.2 (10) | +2.9 (56) | -5.5 (31) |
| Lagging book, US-facing books only | +2.3 (8) | -4.7 (10) | +12.6 (124) | -15.4 (83) |
| Exchange agrees (rates the side above the sharp book) | +2.8 (16) | +2.3 (29) | -15.1 (145) | -1.6 (11) |
| Fade the sharp move | +5.4 (9) | -5.2 (9) | -5.7 (19) | -5.4 (20) |
| Win model, simple (logistic) | no bets | +6.1 (75) | -12.9 (332) | -12.6 (82) |
| Every offer, 1 unit (control; no limits applied) | -14.4 (542) | -11.7 (220) | -19.0 (872) | -18.4 (552) |

## College football

| approach | 2023 * | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| The agent as it runs today, stake by confidence | -2.5 (29) | +1.2 (1) | +12.0 (40) | -3.2 (52) |
| Ensemble: two or more leading approaches agree | no bets | no bets | +6.5 (24) | -1.4 (4) |
| Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | -2.5 (66) | +0.5 (5) | +2.3 (96) | +0.6 (107) |
| Follow the sharp move | -8.1 (21) | -1.0 (1) | +9.8 (32) | -6.4 (25) |
| Consensus of all books as the fair price | +1.5 (20) | +3.8 (2) | -13.8 (102) | +10.4 (20) |
| Exchange agrees (rates the side above the sharp book) | +15.5 (30) | +0.9 (1) | +3.4 (139) | -7.2 (53) |
| Fade the sharp move | +7.8 (21) | +1.5 (1) | -10.7 (31) | +3.5 (25) |
| Price beats the sharp line, US-facing books only, flat | -3.5 (39) | +2.2 (1) | -1.1 (45) | -7.4 (51) |
| Price beats the sharp line, flat | -1.1 (67) | +0.1 (6) | +4.5 (97) | -10.9 (108) |
| Short-priced favourites 1.25-1.60, two-leg parlays | -12.9 (68) | -1.0 (1) | -5.8 (95) | -3.7 (119) |
| Short-priced favourites 1.25-1.60, singles | -15.1 (143) | -1.7 (3) | -7.4 (204) | -2.1 (245) |
| Win model, simple (logistic) | no bets | +2.8 (3) | -28.8 (248) | +10.0 (283) |
| Lagging book (one price well above the others' middle) | +4.5 (79) | +5.8 (6) | -27.3 (260) | -1.4 (97) |
| Lagging book, US-facing books only | +2.2 (43) | +4.0 (5) | -36.9 (242) | +0.5 (55) |
| Win model, trees (gradient boosting) | no bets | +3.1 (4) | -21.4 (292) | -32.7 (334) |
| Every offer, 1 unit (control; no limits applied) | -30.3 (989) | +0.8 (12) | -76.1 (1577) | -71.9 (1858) |

## NBA

| approach | 2023-24 * | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|---|
| Price beats the sharp line, flat | +5.8 (210) | -3.4 (114) | +35.3 (295) | -6.1 (46) |
| Price beats the sharp line, US-facing books only, flat | +1.5 (23) | +10.8 (21) | +8.2 (30) | -5.4 (17) |
| Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | +9.5 (209) | -2.0 (114) | +14.8 (293) | -0.1 (46) |
| Lagging book, US-facing books only | -0.7 (8) | +0.8 (3) | +4.8 (158) | +5.1 (104) |
| The agent as it runs today, stake by confidence | -6.8 (26) | -3.9 (21) | +8.1 (57) | +4.8 (19) |
| Ensemble: two or more leading approaches agree | no bets | -0.7 (2) | +8.9 (82) | no bets |
| Consensus of all books as the fair price | -12.5 (46) | -5.8 (99) | +10.9 (254) | -1.9 (11) |
| Follow the sharp move | no bets | +0.9 (1) | no bets | +1.4 (5) |
| Fade the sharp move | no bets | -1.0 (1) | no bets | -1.0 (5) |
| Lagging book (one price well above the others' middle) | -8.2 (107) | -3.5 (191) | -8.9 (610) | +2.6 (14) |
| Short-priced favourites 1.25-1.60, two-leg parlays | +3.6 (40) | -9.1 (47) | -0.2 (85) | -6.4 (27) |
| Exchange agrees (rates the side above the sharp book) | -4.5 (17) | -3.9 (77) | -13.6 (152) | -0.5 (123) |
| Win model, simple (logistic) | no bets | -10.3 (142) | +1.4 (2) | -13.0 (69) |
| Short-priced favourites 1.25-1.60, singles | +5.4 (108) | -8.1 (118) | -14.1 (227) | -5.9 (73) |
| Win model, trees (gradient boosting) | no bets | +9.8 (220) | -65.1 (406) | -10.9 (143) |
| Every offer, 1 unit (control; no limits applied) | -41.1 (758) | -21.8 (739) | -63.7 (1493) | -20.0 (484) |

## NHL

| approach | 2023-24 * | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|---|
| The agent as it runs today, stake by confidence | -0.6 (60) | +17.4 (70) | +4.2 (112) | +8.7 (51) |
| Ensemble: two or more leading approaches agree | no bets | -0.3 (2) | +14.7 (99) | +0.9 (6) |
| Exchange agrees (rates the side above the sharp book) | +8.0 (65) | -6.1 (36) | +12.4 (96) | -4.0 (38) |
| Price beats the sharp line, flat | +2.5 (111) | +9.7 (53) | +3.0 (113) | -11.9 (46) |
| Follow the sharp move | no bets | no bets | no bets | no bets |
| Fade the sharp move | no bets | no bets | no bets | no bets |
| Price beats the sharp line, US-facing books only, flat | -13.6 (48) | +8.5 (37) | -3.5 (73) | -7.7 (23) |
| Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | +2.1 (110) | -1.0 (53) | -4.2 (112) | -3.0 (46) |
| Lagging book, US-facing books only | -4.5 (16) | +1.8 (82) | -8.9 (286) | -10.8 (38) |
| Consensus of all books as the fair price | -1.6 (11) | +4.2 (17) | -4.3 (55) | -21.0 (53) |
| Short-priced favourites 1.25-1.60, singles | -21.3 (306) | -22.6 (235) | -7.5 (562) | +8.8 (238) |
| Win model, simple (logistic) | no bets | +10.4 (249) | -30.7 (820) | -6.7 (239) |
| Short-priced favourites 1.25-1.60, two-leg parlays | -16.5 (140) | -14.4 (97) | -18.1 (233) | +5.0 (101) |
| Lagging book (one price well above the others' middle) | -1.8 (38) | -1.7 (126) | +2.6 (362) | -28.9 (256) |
| Win model, trees (gradient boosting) | no bets | -13.2 (435) | -22.4 (741) | -23.9 (192) |
| Every offer, 1 unit (control; no limits applied) | -38.5 (1566) | -22.2 (1201) | -103.2 (2679) | -51.7 (1185) |

## MLB

| approach | 2023 * | 2025 | 2026 |
|---|---|---|---|
| Price beats the sharp line, flat | +3.1 (14) | +24.1 (292) | +17.4 (389) |
| Price beats the sharp line, US-facing books only, flat | no bets | +20.4 (128) | +0.7 (129) |
| Short-priced favourites 1.25-1.60, singles | +2.1 (7) | +23.6 (454) | -4.6 (395) |
| Short-priced favourites 1.25-1.60, two-leg parlays | no bets | +22.7 (196) | -8.2 (174) |
| Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | +1.3 (13) | -3.7 (291) | +13.1 (387) |
| The agent as it runs today, stake by confidence | -1.8 (3) | +8.0 (301) | +1.0 (231) |
| Ensemble: two or more leading approaches agree | no bets | no bets | +3.5 (74) |
| Follow the sharp move | no bets | +1.5 (5) | no bets |
| Win model, simple (logistic) | no bets | no bets | -1.3 (827) |
| Fade the sharp move | no bets | -1.4 (5) | no bets |
| Lagging book, US-facing books only | no bets | -14.4 (111) | -5.9 (731) |
| Exchange agrees (rates the side above the sharp book) | +0.9 (1) | -6.5 (73) | -13.9 (345) |
| Consensus of all books as the fair price | +0.3 (2) | -8.9 (25) | -14.2 (341) |
| Lagging book (one price well above the others' middle) | +1.8 (5) | -29.9 (196) | -20.7 (1197) |
| Win model, trees (gradient boosting) | no bets | no bets | -56.5 (983) |
| Every offer, 1 unit (control; no limits applied) | -2.4 (62) | -152.9 (3808) | -108.0 (3294) |

## Premier League

| approach | 2023-24 * | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|---|
| Lagging book (one price well above the others' middle) | -3.4 (49) | +16.9 (133) | +25.5 (335) | +8.8 (149) |
| Win model, trees (gradient boosting) | no bets | no bets | +10.8 (273) | +15.6 (106) |
| Lagging book, US-facing books only | +1.5 (2) | +0.4 (3) | +9.3 (28) | +3.1 (100) |
| Fade the sharp move | +0.4 (57) | +9.1 (86) | +11.7 (177) | -8.5 (84) |
| Consensus of all books as the fair price | -1.0 (15) | +4.4 (88) | +0.6 (63) | +1.8 (21) |
| Ensemble: two or more leading approaches agree | no bets | no bets | +6.4 (116) | -3.5 (110) |
| Short-priced favourites 1.25-1.60, singles | -0.5 (23) | -5.2 (38) | +9.4 (59) | -1.6 (21) |
| Short-priced favourites 1.25-1.60, two-leg parlays | +0.6 (7) | -1.2 (9) | +5.4 (10) | -2.0 (2) |
| Exchange agrees (rates the side above the sharp book) | +0.1 (18) | -0.1 (85) | +8.2 (152) | -6.2 (77) |
| The agent as it runs today, stake by confidence | +0.6 (9) | -0.7 (10) | -1.9 (12) | +0.3 (5) |
| Price beats the sharp line, US-facing books only, flat | -4.4 (8) | -1.6 (5) | +1.1 (31) | -4.0 (33) |
| Win model, simple (logistic) | no bets | no bets | -1.7 (260) | -3.2 (45) |
| Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | -2.6 (75) | -2.4 (93) | -5.1 (193) | +1.3 (106) |
| Follow the sharp move | -6.7 (63) | -1.1 (96) | -4.8 (186) | -10.4 (82) |
| Every offer, 1 unit (control; no limits applied) | -19.4 (296) | -6.1 (493) | -20.9 (967) | +0.7 (419) |
| Price beats the sharp line, flat | -24.0 (76) | -14.7 (93) | -21.9 (193) | +4.6 (106) |

Net units (bets). * first season on disk, default settings, not ranked.

## The window: 5 or more of the six sports in season

| cycle | window | days | games on disk | offers |  | role |
|---|---|---|---|---|---|---|
| 2023-24 | 2023-10-09 to 2024-01-10 | 94 | 2023-10-10 to 2024-01-08 | 4213 | part | no earlier games, not counted |
| 2024-25 | 2024-10-04 to 2025-01-22 | 111 | 2024-12-12 to 2025-01-20 | 1067 | part | tested |
| 2025-26 | 2025-10-07 to 2026-01-21 | 107 | 2025-10-07 to 2026-01-19 | 4762 | whole | tested |
| 2026-27 | 2026-09-28 to 2027-01-28 | 123 | 2026-09-28 to 2026-12-06 | 3710 | part | tested |

All sports together; a cycle is bet with what was known before its window opened.

| approach | 2023-24 | 2024-25 | 2025-26 | 2026-27 | tested net | luck range | rest of the year |
|---|---|---|---|---|---|---|---|
| Lagging book (one price well above the others' middle) | +0.7 (322) | +8.2 (13) | +61.1 (1010) | +10.2 (59) | +79.6 | -2 to +166 | -28.8 |
| Lagging book, US-facing books only | +0.9 (77) | +1.6 (16) | +36.6 (566) | +3.7 (155) | +41.9 | -16 to +100 | -65.0 |
| Price beats the sharp line, flat | -7.5 (547) | +20.9 (120) | +38.6 (507) | -17.7 (311) | +41.8 | -27 to +110 | +4.0 |
| Consensus of all books as the fair price | -13.2 (113) | +14.5 (88) | +27.4 (65) | -3.8 (8) | +38.1 | +5 to +72 | -15.2 |
| **The agent as it runs today, stake by confidence** | -0.5 (144) | +8.4 (39) | +7.4 (177) | +9.8 (137) | +25.6 | -5 to +57 | +27.4 |
| Ensemble: two or more leading approaches agree | no bets | -2.0 (2) | +16.4 (39) | +3.7 (63) | +18.1 | -5 to +41 | -13.3 |
| Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked | +7.3 (551) | +1.8 (119) | +10.3 (504) | -0.7 (310) | +11.3 | -11 to +34 | +3.7 |
| Fade the sharp move | +13.6 (87) | -2.5 (15) | +20.0 (80) | -10.1 (70) | +7.3 | -19 to +34 | -24.4 |
| Follow the sharp move | -16.9 (92) | +5.0 (17) | -2.5 (86) | +2.5 (67) | +5.0 | -20 to +27 | -7.5 |
| Price beats the sharp line, US-facing books only, flat | -12.8 (146) | +5.7 (40) | +19.1 (134) | -21.2 (123) | +3.5 | -35 to +40 | +25.8 |
| Win model, simple (logistic) | no bets | -3.2 (23) | -2.7 (51) | +3.0 (11) | -3.0 | -25 to +18 | -84.7 |
| Exchange agrees (rates the side above the sharp book) | +22.9 (147) | -5.7 (46) | +12.7 (149) | -12.3 (110) | -5.3 | -33 to +21 | -22.5 |
| Win model, trees (gradient boosting) | no bets | +22.1 (247) | -3.7 (503) | -45.7 (515) | -27.3 | -106 to +53 | -65.1 |
| Short-priced favourites 1.25-1.60, two-leg parlays | -31.6 (301) | -17.0 (80) | -30.4 (349) | -2.4 (269) | -49.8 | -98 to -4 | +3.9 |
| Short-priced favourites 1.25-1.60, singles | -36.4 (644) | -22.3 (179) | -25.2 (735) | -10.3 (541) | -57.8 | -100 to -16 | +11.1 |
| Every offer, 1 unit (control; no limits applied) | -146.0 (4213) | -15.0 (1067) | -162.2 (4762) | -133.7 (3710) | -310.9 | -387 to -239 | -455.4 |

The approach in bold is the best by season. The window results use the same games as the season results, so they are not a second, independent test.

## Not run by season

- Approach 12: its rules are re-chosen by calendar month inside tools/lab_cells.py.
- Approach 14: the version-1 pick log covers October to December 2026 only, all inside the newest season, so no season has earlier picks.
- Approach 2b: the agent's monthly re-tuning lives in tools/lab_walk.py and works by calendar month.

[[Dashboard]]
