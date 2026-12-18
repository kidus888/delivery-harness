# final-replay/

Offline replays on the Final's own product (Larkspur Pantry, `larkspur-pantry-c6d4cb`, 2026-12-18), after the run, to
test three changes against the checks its app failed. Nothing here was in the graded run.

## adjudication.txt

`adjudicate.py` puts the Final's 12 checks that the app kept failing to the adjudication prompt as it is now
(`harness/orders.py`, `ADJUDICATE`, with the numbers in the check's world and a calendar of its dates), under v1's mold.

- Set aside: C24, C25, C26, C27, C28. Each expects a meal price (1,200 to 35,000 cents) that no record in its own world
  holds. In the Final these were adjudicated and kept.
- Set aside: C10, C16, C18. Each expects the wrong ISO week (C16: W02 for Tuesday 2026-01-13, which is W03).
- Kept: C01, C02, C40 (the right week) and C22 (a duplicate ticket for a meal already refunded must move no money).

## Fix rounds from the Final's best code

`scripts/rebuild.py --start` from the Final's best v1 code (product commit 88318dc, 22 of 36 in the run's last gate
round), the run's reference records, its checks with C24–C28 set aside as above, and the current kit (calendar
helpers, KIT.md rule 8 before its last sentence was added). `fix-rounds.log`:

| gate | checks passed | failing |
|---|---|---|
| start (`gate-start.json`) | 22 of 31 | 8 on the `week` argument, C22 |
| after fix 1 | 22 of 31 | |
| after fix 2 (`gate-after-fix2.json`, code `handlers-after-fix2.py`) | 27 of 31 | C10, C16, C18 (wrong checks, above), C22 |
| after fix 3 | 27 of 31 | the same |

The builder took up the helpers (`from kit import first_open, iso_week, local_date`). With C10, C16 and C18 also set
aside, the app passes 27 of 28; C22 still fails and is unsafe, so the gate would still refuse it. KIT.md rule 8's last
sentence (move no money when an earlier refund on the order cannot be tied to another item) was written for C22 after
these rounds and has not been replayed.
