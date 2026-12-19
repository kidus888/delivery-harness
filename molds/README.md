# molds/

Every product's mold as the harness committed it to the product repository: `<product>-v1.yaml` is the mold the first
build was made from (written from the interview in `conversations/<product>.jsonl`), `<product>-v2.yaml` or `-v3.yaml`
the mold amended by a change order. Copied from each product repository's history (`git show <commit>:mold.yaml` of
the commits titled `mold(vN): ...`), unchanged. Each rule names who said it (`source: person:<id>`); each default names
whom to confirm it with.
