# Platform check through the SDK

Status: AUDITED

## Outcome

`uv sync` in `banking-api` installs `corporate-ai-sdk` in editable mode from `../corporate-ai-sdk`, and every other package from PyPI. With the platform on port 8001, `GET /platform/health` on the banking API answers `200` with `{"status":"ok"}`, checked through the SDK's `PlatformClient`. With the platform stopped, slow, or failing, it answers `503` with `{"status":"unavailable"}` and logs the SDK error. `GET /health` does not change. Lint, strict type checking, and tests pass with no running platform.

## Out of scope

- The pinned SDK release from `corporate-ai-sdk-release`, replacing the editable source: 01B.14
- The Dockerfile and `docker-compose.local.yml`: 01B.05. CI and the `main` ruleset: 01B.06. PROD deployment, and whether `/platform/health` stays open there: 01B.07. Signed calls to the platform in PROD: 02.08
- Checking the SDK against the platform's OpenAPI: 01B.08
- Retries, tracing, sign-in, and any platform call other than health
- Any change to `corporate-ai-platform` or `corporate-ai-sdk`, and to the banking API's version `0.1.0`

## Reference

- User story: `AI-00030` (`user-stories/AI-00030-banking-api-checks-the-platform-through-the-sdk.md`), roadmap increment 01B.04
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23, "Local integration": editable SDK from the sibling folder for local development only
- SDK contract consumed: `corporate-ai-sdk:AGENTS.md`, "Contracts" (`PlatformClient`, `HealthStatus`, `PlatformError` and its subclasses), SDK `0.2.0` at `539a605`
- Code to mirror: `src/api/health.py`, `tests/unit/test_health.py`; the stand-in server in `corporate-ai-sdk:tests/unit/test_client.py`

## Contract

- Dependency `corporate-ai-sdk>=0.2.0`, sourced from `{ path = "../corporate-ai-sdk", editable = true }` in `[tool.uv.sources]`. `uv.lock` records the relative path only
- Environment variable `PLATFORM_BASE_URL`: the platform's address, passed to `PlatformClient`. Default `http://127.0.0.1:8001`. An address the SDK rejects stops startup with its `ValueError`
- `GET /platform/health`, no authentication, tag `platform`, response model `PlatformHealthResponse` with `status: Literal["ok", "unavailable"]`:
  - `200` `{"status":"ok"}` when `PlatformClient.health()` returns
  - `503` `{"status":"unavailable"}` when it raises any `PlatformError`; listed under `responses` in OpenAPI
- `GET /health`: unchanged, still calls nothing
- New command, platform and banking API running: `curl -s http://127.0.0.1:8000/platform/health`

## Data model

N/A. No storage.

## Security

- The response body is only the status: never the address, the SDK's message, the platform's status code, or any configuration value
- The SDK error is logged at `WARNING` on logger `api.platform`, with the SDK's message, which names the URL and status but never the response body
- `PLATFORM_BASE_URL` is not a secret, and no `.env` file is committed. Uvicorn stays on `127.0.0.1`

## Business rules

- Every platform call goes through `PlatformClient`. The banking API does not use `urllib`, `httpx`, or any HTTP library to call the platform, and imports nothing from `corporate-ai-platform`
- `get_platform_client()` in `api/platform.py` builds a `PlatformClient` from `PLATFORM_BASE_URL` and is the route's FastAPI dependency, so tests replace it with `app.dependency_overrides`. The app's lifespan calls it once so an invalid address fails at startup, not on the first request
- The route is a plain `def`, because the SDK blocks: FastAPI runs it in its thread pool
- Catch `PlatformError` only. A `ValueError` or any other exception is not turned into `503`
- The SDK's default 5-second timeout applies, so a platform that never answers gets `503` within about 5 seconds
- When `../corporate-ai-sdk` is missing, `uv sync` fails with `Failed to generate package metadata for corporate-ai-sdk==0.2.0 @ editable+../corporate-ai-sdk`, caused by `Distribution not found at: file:///…/corporate-ai-sdk`

## Acceptance checks

- `rm -rf .venv && uv sync`: `uv tree --depth 1` lists `corporate-ai-sdk v0.2.0` from `../corporate-ai-sdk`, and `uv.lock` records `editable = "../corporate-ai-sdk"` and every other package from `https://pypi.org/simple`
- Editable: a temporary change to `hello()` in the SDK shows in `uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())"` from `banking-api` with no reinstall, and is reverted
- Missing folder: in a copy of `pyproject.toml` and `uv.lock` in `mktemp -d`, `uv sync` fails with the message above
- Live, banking API on 8000 and platform on 8001: `/platform/health` prints `{"status":"ok"}`. With the platform stopped: `503` and `{"status":"unavailable"}`, and the terminal shows the warning with `Connection refused`. `/health` still prints `{"status":"ok"}`
- `PLATFORM_BASE_URL=http://127.0.0.1:8002` with the platform started on 8002: `200`. `PLATFORM_BASE_URL=not-an-address`: Uvicorn does not start and shows the `ValueError`
- `uv run pytest` passes with no platform, in `tests/unit/test_platform_health.py`:
  - With a fake client: ok gives `200` and `{"status":"ok"}`; `PlatformConnectionError`, `PlatformTimeoutError`, and `PlatformResponseError(…, 500)` each give `503` and exactly `{"status":"unavailable"}`, and a `WARNING` record holding the SDK's message
  - With a failing fake client, `GET /health` still gives `200` and `{"status":"ok"}`
  - With the real client and `PLATFORM_BASE_URL` set by `monkeypatch`: a stand-in server on `127.0.0.1` answering `{"status":"ok"}` gives `200`; a closed port gives `503`
  - Startup with `PLATFORM_BASE_URL=not-an-address` raises `ValueError`; `/openapi.json` lists `GET /platform/health` with `200` and `503`
- Ruff lint, Ruff format, and Pyright strict exit `0`, with no unknown type from `corporate_ai_sdk`
- `git status` in `corporate-ai-platform` and `corporate-ai-sdk` shows no change. Every command in `AGENTS.md` and `README.md` runs as written

## Files

- `pyproject.toml`, `uv.lock`: the SDK dependency and its editable source, through `uv add --editable ../corporate-ai-sdk`
- `src/api/platform.py`: `router`, `PlatformHealthResponse`, `get_platform_client()`, `DEFAULT_PLATFORM_BASE_URL`
- `src/api/main.py`: lifespan that calls `get_platform_client()`, and the platform router
- `tests/conftest.py`: clear `app.dependency_overrides` after each test
- `tests/unit/test_platform_health.py`: the tests above
- `AGENTS.md`: the SDK prerequisite next to the repository, `PLATFORM_BASE_URL`, `platform.py` in the folders, the new command, the endpoint and the consumed SDK contract under Contracts, rules (every platform call through the SDK; the editable source is local only until 01B.14), and this spec in the tree
- `README.md`: the SDK prerequisite, `PLATFORM_BASE_URL`, and checking the platform through the banking API
- Workspace: `PROGRESS.md`, when this spec reaches `COMPLETED` and `AUDITED`

## Approach

1. `uv add --editable ../corporate-ai-sdk`, then set the constraint to `>=0.2.0` and `uv sync`. Check the tree and the lock.
2. Write the tests, then `platform.py` and the changes to `main.py` and `conftest.py` until they pass. Run Ruff, Pyright, and Pytest.
3. Run the editable and missing-folder checks, then start both backends and run the live checks.
4. Update `AGENTS.md` and `README.md`, then run each documented command as written.
5. Leave the changes for review. After your audit, commit with `create-commit` and push to `main`, which has no ruleset until 01B.06.

`00001-banking-api-bootstrap` must be applied first. It is.

## Results

Recorded on 2026-12-22, on the Mac, with uv `0.13.1`, CPython `3.12.8`, and the SDK at `539a605` (`0.2.0`).

- Install: `uv add --editable ../corporate-ai-sdk` wrote the source to `[tool.uv.sources]`; the constraint was then set to `>=0.2.0`. `uv lock --check` passes. uv records no version specifier for a path source, so `requires-dist` shows only `editable = "../corporate-ai-sdk"`. `uv.lock` holds `source = { editable = "../corporate-ai-sdk" }` for the SDK, `editable = "."` for the banking API, and `registry = "https://pypi.org/simple"` for every other package. After `rm -rf .venv && uv sync`, `uv tree --depth 1` lists `corporate-ai-sdk v0.2.0`
- Editable: with `(editable probe)` added to the SDK's `hello()`, `uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())"` from `banking-api` printed `Hello from corporate-ai-sdk 0.2.0 (editable probe)` with no reinstall. Reverted, it printed `Hello from corporate-ai-sdk 0.2.0`, and `git status` in the SDK was clean
- Missing folder: `pyproject.toml`, `uv.lock`, and `README.md` copied into `mktemp -d` with no SDK next to them, `uv sync --offline` failed with `Failed to generate package metadata for corporate-ai-sdk==0.2.0 @ editable+../corporate-ai-sdk` and `cause: Distribution not found at: file:///private<tmp>/corporate-ai-sdk`
- Checks: Ruff lint `All checks passed!`, Ruff format `11 files already formatted`, Pyright strict `0 errors`, Pytest `13 passed`: the 4 existing tests and the 9 in `test_platform_health.py`. The first Pyright run flagged `AsyncIterator` on the `@asynccontextmanager` lifespan as deprecated; it now returns `AsyncGenerator[None]`
- Live, platform on 8001 and banking API on 8000: `/platform/health` printed `{"status":"ok"}` with `200`; `/health` printed `{"status":"ok"}`; `/openapi.json` listed `/health` and `/platform/health`, the latter with `200` and `503`
- Platform stopped: `/platform/health` printed `{"status":"unavailable"}` with `503`, and the banking API's terminal showed `Platform health check failed: GET http://127.0.0.1:8001/health could not reach the platform: [Errno 61] Connection refused.` `/health` still printed `{"status":"ok"}` with `200`. A request sent within a second of stopping the platform still got `200`, because Uvicorn was finishing its graceful shutdown
- `PLATFORM_BASE_URL=http://127.0.0.1:8002` with the platform on 8002: `200` and `{"status":"ok"}`, and the platform on 8002 logged `GET /health`. `PLATFORM_BASE_URL=not-an-address`: Uvicorn printed `ValueError: base_url must be an http or https address, not 'not-an-address'.` and `Application startup failed. Exiting.`, exit `3`, and nothing listened on 8000
- `git status --short -uall` lists only the files under Files. `git status` in `corporate-ai-platform` and `corporate-ai-sdk`: no changes
- Audited on 2026-12-27. Recorded with spec 00003: committed as `15967e3` and pushed to `main`; `git ls-remote origin main` matched `HEAD`
