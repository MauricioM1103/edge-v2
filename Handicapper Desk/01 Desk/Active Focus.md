---
type: desk
updated: 2026-12-17
tags: [desk, focus]
---

# Active focus

What the desk is working on now. This note holds research work only. Real picks and stakes stay in the app, never in this vault.

## Now

- [ ] Record order books on NFL and college football game days for two weeks. See [[Queue depth on football game days]].
- [ ] Run `tools/mm_depth_pair.py` again on the new recordings and update [[Findings]].
- [ ] Paper-run [[Sell both sides pair]] before any real order. See [[Recommendation]].

## Waiting on more data

- [ ] [[Does the value maker hold on more games]]

## Not being pursued

Quoting during play, joining the best bid and ask in one market, the classic formula as pasted. Reasons are in [[Findings]]. Following sharp money on Kalshi: ten rules, none paid. See [[Kalshi sharp-money tests]].

## Everything still open

```dataview
TABLE WITHOUT ID file.link AS "insight", status, confidence, created
FROM "04 Research"
WHERE type = "insight" AND status != "settled"
SORT created DESC
```

Desk: [[Dashboard]].
