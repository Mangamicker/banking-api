# AGENTS.md

Instructions for `banking-api`. Rules shared by every repository live in the workspace `AGENTS.md`; this file covers only this repository.

## Responsibility

The banking domain behind the Banking Contract Explainer and Process Navigator: banking workflows, banking tools, the core banking simulator, ownership checks, and financial calculations. It is the first consumer of the corporate AI platform, which it calls through `corporate-ai-sdk`.

Owned artifacts: the banking API and its public OpenAPI document.

## Current folders

```text
banking-api/
  .cursor/specs/      Specs for this repository
  src/api/            FastAPI application (`api.main:app`)
    health.py         `GET /health` router and `HealthResponse`
    platform.py       `GET /platform/health` router, `PlatformHealthResponse`, and `get_platform_client()`
  tests/              Pytest suite
    conftest.py       `client` fixture: in-memory `TestClient` over `api.main:app`; clears `app.dependency_overrides` after each test
    unit/             API tests that need no server, network, or other service
  pyproject.toml      Project metadata, dependencies, Ruff, Pytest, and Pyright settings
  uv.lock             Locked dependencies, committed
  .python-version     Python 3.12
```

Create the other folders from section 23 of `BANKING_AI_PLATFORM_SPEC_v2.md` only when an increment needs them.

## Commands

Run from the repository root. Requires Python 3.12, `uv`, and the `corporate-ai-sdk` repository cloned next to this one, at `../corporate-ai-sdk`.

| Purpose | Command |
| --- | --- |
| Install | `uv sync` |
| Run | `uv run uvicorn api.main:app --reload --port 8000` |
| Lint | `uv run ruff check .` and `uv run ruff format --check .` |
| Type check | `uv run pyright` |
| Test | `uv run pytest` |
| Health check (server running) | `curl -s http://127.0.0.1:8000/health` |
| Platform check (server and platform running) | `curl -s http://127.0.0.1:8000/platform/health` |

The health check prints `{"status":"ok"}`. With the server running, the docs are at `http://127.0.0.1:8000/docs`. The test command needs no running server or platform: tests call the app in memory and exit non-zero on any failure.

`uv sync` installs the SDK in editable mode from `../corporate-ai-sdk`, so a change to the SDK's code applies to the banking API on its next run, with no reinstall. Every other package comes from PyPI. Without that folder, `uv sync` fails with `Distribution not found at: file:///…/corporate-ai-sdk`.

Port 8000 belongs to the banking API and 8001 to the platform, so both run at the same time. To run them together, start the platform in another terminal with `uv run uvicorn api.main:app --port 8001` in `../corporate-ai-platform`, as its `AGENTS.md` describes; each health check then answers on its own port, and the platform check prints `{"status":"ok"}`. With the platform stopped, the platform check answers `503` with `{"status":"unavailable"}` and the banking API's terminal shows `Platform health check failed:` with the SDK's error.

### Configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `PLATFORM_BASE_URL` | `http://127.0.0.1:8001` | The platform's address, passed to the SDK's `PlatformClient` |

For example, `PLATFORM_BASE_URL=http://127.0.0.1:8002 uv run uvicorn api.main:app --port 8000` checks a platform on port 8002. An address the SDK rejects, such as `not-an-address`, stops startup with its `ValueError`.

## Git and GitHub

The remote `origin` is `git@github.com-mangamicker:Mangamicker/banking-api.git`: the GitHub repository `Mangamicker/banking-api`, reached through the SSH host alias `github.com-mangamicker` that the platform and SDK remotes also use. The Mac's `~/.ssh/config` gives that alias the Mangamicker key; plain `github.com` uses a different identity. The default branch is `main`.

The repository is public. Anything pushed can be read by anyone, forever.

## Contracts

- Owns the banking API OpenAPI, served at `/openapi.json`. Title `Banking API`, version `0.1.0`.
- `GET /health`: no authentication, returns `200` with `{"status":"ok"}` (schema `HealthResponse`). It reports only that the process is alive, calls nothing, and exposes no configuration, version, or host details.
- `GET /platform/health`: no authentication locally, schema `PlatformHealthResponse` (`status: Literal["ok", "unavailable"]`). Returns `200` with `{"status":"ok"}` when `PlatformClient.health()` returns, and `503` with `{"status":"unavailable"}` when it raises any `PlatformError`. The body never holds the address, the SDK's message, or the platform's status. Whether it stays open in PROD is decided in 01B.07.
- Consumes `corporate-ai-sdk>=0.2.0`, installed in editable mode from `../corporate-ai-sdk` until 01B.14 pins a release from the private registry: `PlatformClient(base_url).health()`, `HealthStatus`, and `PlatformError` with its subclasses, as the SDK's `AGENTS.md` describes. Through it, the platform's `GET /health`.

## Repository rules

- Banking business logic, banking workflows and tools, ownership checks, financial calculations, and the core banking simulator live here, never in `corporate-ai-platform` or `corporate-ai-sdk`.
- Every platform call goes through `corporate-ai-sdk`. Never call the platform with an HTTP library directly, and never import platform code. If the SDK lacks something, agree it in an SDK story first.
- The editable SDK source in `[tool.uv.sources]` is for local development only. CI and PROD use a pinned release from the private registry, which 01B.14 brings; nothing may depend on the sibling folder staying.
- Routes that call the SDK are plain `def`, because the SDK blocks; FastAPI runs them in its thread pool. They catch `PlatformError` only, and log it on the module's logger at `WARNING`, never in the response.
- Tests replace `get_platform_client` with `app.dependency_overrides`, or point `PLATFORM_BASE_URL` at a stand-in server on `127.0.0.1`. They never need a running platform or the network.
- Customer identity comes from the token, never from model output or the request body.
- Financial calculations are deterministic and use `Decimal`; a model never does arithmetic.
- Python 3.12 only: `requires-python = ">=3.12,<3.13"`.
- Pyright runs in `strict` mode over `src/` and `tests/`. Ruff targets `py312`.
- Every behavior change adds or updates a test under `tests/`. Tests assert the status and the exact body or error location, and use synthetic data only.
- The test client needs `httpx2`, not `httpx`: Starlette builds `TestClient` on it, and with `httpx` Pyright strict cannot type the client.
- Add dependencies with `uv add` (or `uv add --dev`) so `pyproject.toml` and `uv.lock` change together.
- Uvicorn binds to `127.0.0.1`. Do not expose the API on the network locally.
- `/health` stays open without sign-in. Every banking endpoint is protected before it is exposed.
- No secrets, tokens, account IDs, addresses, or real data in Git: the repository is public.

## Specs

```text
.cursor/specs/
  00001-banking-api-bootstrap/spec.md   AI-00029, roadmap 01B.03
  00002-platform-check-through-sdk/spec.md   AI-00030, roadmap 01B.04
```
