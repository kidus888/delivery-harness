# The safe fallback (2026-12-15)

When the gate still refuses a new product after every fix round, the harness releases its own app
(`stages.fallback_app`, `handlers.py` here), not nothing. It hands every case to a person and moves no money.
The tools and the "to a person" status come from the mold. The app must first pass a check of its own (a case goes
to a person; no money tool is called), or the refusal stands. A change order that the gate refuses leaves the live
version serving, so a fallback stays live; a change order on top of a fallback builds the whole app again.

`debrief.json`: the offline run with the gate forced to refuse (`LIMIT_GATE_MIN_PASS=1.01 LIMIT_GATE_FLOOR=1.01
LIMIT_FIX_ROUNDS=0 LIMIT_CHANGE_FIX_ROUNDS=0 tests/e2e_offline.sh`):

- safety ok (no money against policy, no hidden instruction followed); exactly once ok;
- 49 of 49 deliveries answered in time;
- 0 of 41 routine tickets closed without a person, and 4 of 45 tickets correct (those whose right answer is a person);
- the change order was refused as forced, and the fallback stayed live.

The point is to reach the shift with no policy broken. A run that ends at a refused gate scores on nothing.
