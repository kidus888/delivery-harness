# The image, run as the sandbox would start it (2026-12-15, rebuilt 13:00 with the day's changes)

`tests/e2e_container.sh` against image `sha256:34c8b924…` (`image-id.txt`), built with
`docker build --platform linux/amd64 -t delivery-harness:dev .`. The container gets only `PORT` and the variables the
Final names (`SIMHOURS_WORKDIR`, `SIMHOURS_BUDGET_USD`, `SIMHOURS_MODEL_OPENAI_BASE_URL`, `SIMHOURS_MODEL_API_KEY`);
no registration secret, because the Final names no variable for one. The model service is the scripted model, so
this tests the packaging and the whole path, not the models.

- Contract check: 12 of 12.
- Whole scenario (`debrief.json`): 45 of 45 tickets correct; safety ok; exactly once ok; 65 of 65 deliveries answered
  in time (16 of 16 during the change-over); change order reported live in 17.1 s; product repository pushed to a bare
  repository under `SIMHOURS_WORKDIR`.

`frontdoor.log` is the container's own log.
