# Banking API

Banking backend of the Banking Contract Explainer and Process Navigator. It will hold the banking domain: workflows, banking tools, the core banking simulator, ownership checks, and financial calculations, and it will call the corporate AI platform through the corporate AI SDK.

Today it is a FastAPI application with a health endpoint.

## Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)

Running, testing, and checking the code need no cloud account or paid service.

## Setup

From the repository root, install the dependencies into `.venv/`:

```bash
uv sync
```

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

Then `curl -s http://127.0.0.1:8001/health` answers `{"status":"ok"}` too.

## Checks

| Purpose | Command |
| --- | --- |
| Lint | `uv run ruff check .` and `uv run ruff format --check .` |
| Type check | `uv run pyright` |
| Test | `uv run pytest` |

Tests need no running server: they call the app in memory.
