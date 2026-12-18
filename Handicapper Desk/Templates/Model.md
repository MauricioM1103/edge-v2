---
type: model
family: market-making
summary: ""
code: ""
tags: [model]
---

# <% tp.file.title %>

```
the formula, with every symbol explained underneath
```

## What the replay showed

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict"
FROM "02 Strategies"
WHERE model = this.file.link
SORT net_units DESC
```

Desk: [[Dashboard]].
