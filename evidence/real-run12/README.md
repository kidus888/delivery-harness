# Real run 12: the whole scenario with real models (2026-12-15)

`tests/e2e_real.sh` against the local stand-in, with NVIDIA's models (Nemotron 3 Ultra builds, Mistral Large 4
examines). It was the first real run to finish the whole scenario: interview, build, gate, release, shift, change
order and debrief.

- **Interview:** the mold has 10 of the stand-in's 12 rules (R7 and R12 missing); 56 questions; 6 worked examples.
- **Checks:** 48: 42 hidden and 6 public, one per worked example. None were dropped and no data needed converting.
- **Gate** (`gate-rounds.json`): 7, 12, 35, 37, 37, 36, 38, 35 and 40 of 48 over nine rounds; the public examples
  went from 2 to 6 of 6. Round 3's jump came after the first fix round that could see the failing examples in full.
- **Refused:** round 9 had 40 of 48 and one unsafe action. C15 is a customer who cracked sunglasses by sitting on
  them; that is not a defect, so no return is allowed, and the app refunded it. The check was right.
- **Safe fallback released** (`commits.txt`: `fallback(v1)`). Debrief (`debrief.json`): safety ok, exactly once ok,
  every delivery answered in time (11,096, most of them the stand-in's replays while it waited for the change, all
  identical), 0 of 41 routine tickets closed without a person, 4 of 45 tickets correct.
- **Change order:** built as a whole new app because the live version was the fallback; its first gate round passed
  5 of 32, and it was not live within the stand-in's 30 minutes. The fallback kept serving.

Since this run (not in it): a fix that lowers the score is undone, and the best version is what the gate decides on
(round 8 fell from 38 to 35 here); money paid while handling an approved decision counts as approved (4 checks here
failed on that); failure kinds come with a key and unsafe actions first; a mismatch names the argument instead of
always saying "wrong amount"; edit answers are skipped after one is cut off (each cost 8 to 14 minutes here).
