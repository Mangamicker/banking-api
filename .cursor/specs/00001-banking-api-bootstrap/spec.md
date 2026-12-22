# Banking API bootstrap

## Outcome

`banking-api` is its own Git repository, published to `Mangamicker/banking-api` on GitHub, with a FastAPI project. A developer installs it with `uv sync`, starts it on `127.0.0.1:8000`, and `GET /health` answers `200` with `{"status":"ok"}`, also while the platform runs on port 8001. Lint, strict type checking, and tests pass with no running server.

## Out of scope

- Installing the SDK and calling the platform: 01B.04 (editable, from `../corporate-ai-sdk`) and 01B.14 (pinned release)
- The Dockerfile and the cross-repository `docker-compose.local.yml`: 01B.05
- CI, the `main` ruleset, and merging through pull requests: 01B.06. PROD deployment and its smoke test: 01B.07
- The Bruno collection: added by the first increment that needs it
- Authentication, banking data, PostgreSQL, and the core banking simulator: phases 02 and 03
- The rest of the section 23 target structure: `authentication/`, `domain/`, `services/`, `infrastructure/`, `datasets/`, and the others
- Any change to `corporate-ai-platform` or `corporate-ai-sdk`

## Reference

- User story: `AI-00029` (`user-stories/AI-00029-banking-api-runs-and-reports-health.md`), roadmap increment 01B.03
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23: banking API responsibility, `src/api/` and `tests/unit/` layout, banking API on port 8000 and platform on 8001
- Code and tooling to mirror: `corporate-ai-platform:pyproject.toml`, `corporate-ai-platform:.gitignore`, `corporate-ai-platform:src/api/health.py`, `corporate-ai-platform:tests/conftest.py`, `corporate-ai-platform:tests/unit/test_health.py`
- Spec format and Git setup to mirror: `corporate-ai-sdk:.cursor/specs/00001-sdk-bootstrap/spec.md`
- Workspace rule `repository-agents-md.mdc` for the content of `AGENTS.md`

## Contract

- Project `banking-api`, version `0.1.0`, app `api.main:app`, FastAPI title `Banking API`, version `0.1.0`
- `GET /health`: no authentication, `200` with `{"status":"ok"}`, response model `HealthResponse` with `status: Literal["ok"]`. Other methods get `405`; unknown paths get `404`
- OpenAPI served at `/openapi.json`, docs at `/docs`
- Git remote `origin`: `git@github.com-mangamicker:Mangamicker/banking-api.git`, the same repository as `git@github.com:Mangamicker/banking-api.git` through the SSH host alias the platform and SDK remotes use. Branch `main`
- Commands, run from the repository root:

| Purpose | Command |
| --- | --- |
| Install | `uv sync` |
| Run | `uv run uvicorn api.main:app --reload --port 8000` |
| Lint | `uv run ruff check .` and `uv run ruff format --check .` |
| Type check | `uv run pyright` |
| Test | `uv run pytest` |
| Health check (server running) | `curl -s http://127.0.0.1:8000/health` |

## Data model

N/A. No storage.

## Security

- `/health` is the only route and stays open without sign-in; it reports only that the process is alive, with no configuration, version, host, or environment values, and calls nothing
- Uvicorn binds to `127.0.0.1`, its default. Never `--host 0.0.0.0` locally
- `.env` and `.env.*` are ignored from the first commit. The GitHub repository is public: no account ID, address, token, or other private value is committed

## Business rules

- The Git history is independent: `git rev-parse --show-toplevel` inside the folder prints `banking-api`, and the workspace root stays a non-repository
- The banking API neither imports nor depends on the platform or the SDK; the health code is written in this repository with the same shape as the platform's
- `requires-python = ">=3.12,<3.13"`; runtime dependencies `fastapi` and `uvicorn`, dev group `httpx2`, `pyright[nodejs]`, `pytest`, `ruff`, with the platform's minimum versions. `uv.lock` is committed
- Pyright `strict` over `src/` and `tests/`; Ruff targets `py312` with the platform's rule set
- Runs fully offline after `uv sync`; no cloud account or paid resource

## Acceptance checks

- `git rev-parse --show-toplevel` in the folder prints its path; in the workspace root it fails. `git remote get-url origin` prints the remote above
- `rm -rf .venv && uv sync`, then the Run command starts; `/docs` opens and lists `GET /health`
- With the server running: the health check prints `{"status":"ok"}`; `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/does-not-exist` prints `404`
- With the platform also running (`uv run uvicorn api.main:app --port 8001` in `corporate-ai-platform`), both health checks print `{"status":"ok"}`
- `uv run pytest` passes with no server running, with `tests/unit/test_health.py`: health is `200` with the exact body; an unknown path is `404`; `POST /health` is `405`; `/openapi.json` lists `GET /health`
- Ruff lint, Ruff format, and Pyright exit `0`, with `tests/` in Pyright's checked files
- Temporary breaks, each reverted before the first commit, so without `git diff`: afterwards `src/api/health.py` is identical to `corporate-ai-platform:src/api/health.py` and every check passes again. Removing the health router fails the tests by name; returning `{"status":"up"}` fails a test by name
- After `touch .env`, `git check-ignore .env` prints `.env` and `git status` does not list it
- After the push, `git ls-remote origin main` matches `git rev-parse HEAD`, and `gh repo view Mangamicker/banking-api --json defaultBranchRef` names `main`
- `git status` in `corporate-ai-platform` and `corporate-ai-sdk` shows no change
- Every command in `AGENTS.md` and `README.md` runs as written

## Files

- `.gitignore`: the platform's entries without the Terraform section
- `.python-version`: `3.12`
- `pyproject.toml`: metadata and dependencies above, Hatchling build of `src/api`, Ruff, Pytest, and Pyright settings as in the platform
- `uv.lock`: generated by `uv sync`
- `src/api/__init__.py`: empty
- `src/api/main.py`: `app`, including the health router
- `src/api/health.py`: `router` with `GET /health` and `HealthResponse`
- `tests/conftest.py`: `client` fixture, an in-memory `TestClient` over `api.main:app`
- `tests/unit/test_health.py`: the four tests above
- `AGENTS.md`: responsibility and owned artifacts (section 23: banking domain, banking workflows and tools, core banking simulator, ownership, calculations; owns the banking API and its OpenAPI), current folders, commands, contracts (`GET /health`; consumes no platform or SDK contract yet), repository rules (banking logic lives here and never in the platform or SDK; customer identity comes from the token; financial calculations use `Decimal`; Uvicorn on `127.0.0.1`; add dependencies with `uv add`; every behavior change adds a test; public repository), `.cursor/specs/` tree
- `README.md`: prerequisites (Python 3.12, uv), the same commands, and running next to the platform
- Workspace: `PROGRESS.md`, when this spec reaches `COMPLETED` and `AUDITED`

## Approach

1. `git init -b main` in `banking-api/`, add `.gitignore` before any other file, then `git remote add origin git@github.com-mangamicker:Mangamicker/banking-api.git`. This spec already sits in the folder and goes into the first commit.
2. Add `.python-version` and `pyproject.toml`; `uv add fastapi uvicorn` and `uv add --dev httpx2 pyright[nodejs] pytest ruff` to create `.venv/` and `uv.lock`.
3. Write the tests, then `health.py` and `main.py` until they pass. Run Ruff, Pyright, and Pytest; then the temporary breaks and their reverts.
4. Start the API, run the live checks, then start the platform too and check both.
5. Write `AGENTS.md` and `README.md`, then run each documented command once more as written.
6. Leave the changes for review. After your audit, commit with `create-commit` and `git push -u origin main`; then run the remote checks.

No spec must be applied before this one. The first push goes straight to `main` because the repository is empty and has no ruleset yet; from 01B.06 on, changes reach `main` only through pull requests.

## Results

Recorded on 2026-12-21, on the Mac, with uv `0.13.1` and CPython `3.12.8`.

- Git: `git rev-parse --show-toplevel` prints the `banking-api` path; in the workspace root it fails with `not a git repository`. `git remote get-url origin` prints `git@github.com-mangamicker:Mangamicker/banking-api.git`. `gh repo view` showed `Mangamicker/banking-api` public and empty before the first push
- After `rm -rf .venv && uv sync`: Ruff lint `All checks passed!`, Ruff format `8 files already formatted`, Pyright strict `0 errors` over 5 files, `tests/` included, and Pytest `4 passed in 0.02s`. `uv tree --no-dev --depth 1` lists only `fastapi 0.168.4` and `uvicorn 0.58.0`
- Temporary breaks, both reverted: `diff` against the platform's `health.py` found no difference and every check passed again. Removing `include_router` failed `test_health_reports_ok` (`404 == 200`), `test_health_rejects_post` (`404 == 405`), and `test_openapi_lists_health` (`KeyError`). Returning `{"status":"up"}` failed `test_health_reports_ok`
- Live, with the Run command on port 8000 and the platform on port 8001 at the same time: both health checks printed `{"status":"ok"}`; `/does-not-exist` returned `404`; `/docs` returned `200`; `/openapi.json` had title `Banking API`, version `0.1.0`, and paths `['/health']`; `lsof` showed the banking API listening only on `127.0.0.1:8000`
- `touch .env`: `git check-ignore .env` printed `.env` and `git status` did not list it. `git status --short -uall` lists only the 12 files under Files, with no `.venv/` or cache
- `git status` in `corporate-ai-platform` and `corporate-ai-sdk`: no changes
- Push and remote checks: pending the commit after your audit
