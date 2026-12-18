---
type: desk
tags: [desk, brief]
---

# Daily brief

Read this first each day. It fills itself in from the rest of the vault.

## Changed by hand in the last three days

Script-written notes (strategies, runs, rankings) are left out; they change on every run.

```dataview
TABLE WITHOUT ID file.link AS "note", type, dateformat(file.mtime, "ccc d LLL, HH:mm") AS "changed"
FROM "01 Desk" OR "04 Research" OR "05 Models" OR "06 Journal" OR "08 Archive"
WHERE file.mtime >= date(today) - dur(3 days) AND file.name != "Dashboard"
SORT file.mtime DESC
LIMIT 15
```

## Latest runs

```dataview
TABLE date, family, best, best_net_units
FROM "03 Backtests"
SORT date DESC
LIMIT 3
```

## Last three journal entries

```dataview
TABLE WITHOUT ID file.link AS "day", lesson
FROM "06 Journal"
WHERE type = "journal"
SORT file.name DESC
LIMIT 3
```

## Before you close the desk

- [ ] Write today's entry (Daily Journal template).
- [ ] Tick off or reword what moved in [[Active Focus]].
- [ ] Anything learned that outlasts today goes in its own note (Research Insight template).

Desk: [[Dashboard]].
