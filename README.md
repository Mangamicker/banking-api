# Banking API

Banking backend of the Banking Contract Explainer and Process Navigator. It will hold the banking domain: workflows, banking tools, the core banking simulator, ownership checks, and financial calculations, and it calls the corporate AI platform through the corporate AI SDK.

Today it is a FastAPI application with a health endpoint and a check of the platform's health through the SDK.

## Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- The `corporate-ai-sdk` repository cloned next to this one, at `../corporate-ai-sdk`

Running, testing, and checking the code need no cloud account or paid service.

## Setup

From the repository root, install the dependencies into `.venv/`:

```bash
uv sync
```

The SDK is installed in editable mode from `../corporate-ai-sdk`, so changes to it apply here without reinstalling. Every other package comes from PyPI.

## Run

```bash
uv run uvicorn api.main:app --reload --port 8000
```

The API listens on `http://127.0.0.1:8000`, only on this machine. The interactive docs are at `http://127.0.0.1:8000/docs`. Check that it is up:

```bash
curl -s http://127.0.0.1:8000/health
```

It prints `{"status":"ok"}`.

### Next to the platform

The corporate AI platform uses port 8001, so both APIs run at the same time. In another terminal, from `../corporate-ai-platform`:

```bash
uv run uvicorn api.main:app --port 8001
```

Then `curl -s http://127.0.0.1:8001/health` answers `{"status":"ok"}` too. Check the platform through the banking API and the SDK:

```bash
curl -s http://127.0.0.1:8000/platform/health
```

It prints `{"status":"ok"}`. With the platform stopped, it answers `503` with `{"status":"unavailable"}`, and the banking API's terminal shows why.

The banking API looks for the platform at `http://127.0.0.1:8001`. To use another address, set `PLATFORM_BASE_URL` when starting it, for example `PLATFORM_BASE_URL=http://127.0.0.1:8002 uv run uvicorn api.main:app --port 8000`.

## Checks

| Purpose | Command |
| --- | --- |
| Lint | `uv run ruff check .` and `uv run ruff format --check .` |
| Type check | `uv run pyright` |
| Test | `uv run pytest` |

Tests need no running server or platform: they call the app in memory.
