# The harness as one image for the Sim Hours sandbox: serves the front door on $PORT, builds and runs products inside.
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /harness
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY config ./config
COPY harness ./harness
ENV PATH="/harness/.venv/bin:$PATH" HARNESS_ROOT=/harness PYTHONUNBUFFERED=1 \
    HARNESS_REPO_URL=https://github.com/kidus888/delivery-harness
# SIMHOURS_WORKDIR, SIMHOURS_GIT_REMOTE, SIMHOURS_MODEL_*_BASE_URL, SIMHOURS_MODEL_API_KEY and SIMHOURS_BUDGET_USD are read at start.
ENTRYPOINT ["python", "-m", "harness.frontdoor"]
