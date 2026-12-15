# Check data of the wrong type (real run 9, 2026-12-15)

Run 9's examiner wrote `shipping_refunded` in the fake orders of its checks as `false`/`true` in 33 of 42 checks
and as a number in 9 (`run9-checks-as-written.json`). In the client's systems it is the amount of shipping already
refunded, a number. The app (`run9-first-build.py`) read it as an amount, as it should, and crashed on every check
that gave it `false`: 1 of 42 passed (`run9-gate-round1-as-written.json`).

Why the examiner guessed: the interview's two probes used invented ids (`TKT-001`, `ORD-001`) and both returned
"not found", so the mold carried no real record, only the tool's description, which names the field without its type.

Changes:

- The interview prompt says to probe only with ids it has seen, and to ask for a real example when it has none.
- The examiner prompt says an amount is a number (0.0 when none) and a flag is true/false.
- `stages.conform_fixtures` runs after the examiner. Field types come from real records read during the interview;
  where there are none and the checks disagree, one model call decides from the tool descriptions. A value that
  converts without loss is converted (`false` as an amount is 0.0; `"12.50"` is 12.5); a check whose data cannot be
  (`true` as an amount) is dropped with the reason kept.

Run on run 9's checks with the real examiner model (`scripts/rebuild.py --conform --regate`): the model chose
`number` (one call, 5.9 s); 32 checks were converted and 1 dropped (`conform-dropped.json`); the same first build then
passed 6 of 41 (`regate-first.json`). What it still fails are its own bugs, which fix rounds are for.
