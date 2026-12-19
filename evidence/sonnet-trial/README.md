# sonnet-trial/

Claude Sonnet 5.5 (OpenRouter, paid key) as the builder, 2026-12-19, offline on the Final's own v1 mold and checks
(Larkspur Pantry, `larkspur-pantry-c6d4cb`), with the 8 checks the current adjudication sets aside left out (28 active)
and missing read results filled from the reference records. `scripts/rebuild.py --conform --rounds 3`.

| gate | checks passed |
|---|---|
| first build | 16 of 28 |
| after fix 1 | 17 of 28 |
| after fix 2 | 15 of 28 |
| after fix 3 | 17 of 28 |

The first two whole-file answers were cut off at 24,000 and 32,000 tokens (no reasoning tokens: the file itself was
too long); the third passed the code check. Fixes took 23 to 73 s. The trial cost $1.23 on the paid key, about $0.55 of
it in the two cut-off answers. For comparison, Nemotron 3 Ultra's first build in the Final passed 14 of 41 checks
(before 5 wrong checks were set aside) and reached 22 of 36 after 6 fix rounds of 2 to 17 minutes each.
