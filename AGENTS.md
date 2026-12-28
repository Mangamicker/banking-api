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
  infrastructure/docker/
    Dockerfile        Two-stage image `banking-api:local`: installs the locked dependencies and the downloaded SDK wheel, runs Uvicorn on port 8000 as UID 10001
  scripts/
    download_sdk.py   Downloads the SDK release pinned in `pyproject.toml` into `wheels/`; a uv script with inline metadata
  tests/              Pytest suite
    conftest.py       `client` fixture: in-memory `TestClient` over `api.main:app`; clears `app.dependency_overrides` after each test
    unit/             API and script tests that need no server, network, AWS, or other service
  compose.yaml        Compose project `banking-api`: the `banking-api` service only, on `127.0.0.1:8000`, with its health check
  .dockerignore       Allowlist of the image's build context
  pyproject.toml      Project metadata, dependencies, Ruff, Pytest, and Pyright settings; `scripts/` is on the Pytest and Pyright paths
  uv.lock             Locked dependencies, committed
  .python-version     Python 3.12
  wheels/             The downloaded SDK release; ignored by Git
```

Create the other folders from section 23 of `BANKING_AI_PLATFORM_SPEC_v2.md` only when an increment needs them.

## Commands

Run from the repository root, on macOS, Linux, or Windows (PowerShell, no WSL). Requires `uv`, which installs Python 3.12 if missing, and AWS CLI `2.32` or later with access to the project's AWS account through an AWS Builder ID. The first `aws login --profile aws-tech-learn` on a computer creates the profile and asks for the region: `us-east-2`.

| Purpose | Command |
| --- | --- |
| Sign in (before downloading the SDK) | `aws login --profile aws-tech-learn` |
| Download the SDK (once per pin) | `uv run scripts/download_sdk.py --profile aws-tech-learn` |
| Install | `uv sync` |
| Run | `uv run uvicorn api.main:app --reload --port 8000` |
| Lint | `uv run ruff check .` and `uv run ruff format --check .` |
| Type check | `uv run pyright` |
| Test | `uv run pytest` |
| Health check (server running) | `curl -s http://127.0.0.1:8000/health` |
| Platform check (server and platform running) | `curl -s http://127.0.0.1:8000/platform/health` |
| One command against the sibling SDK | `uv run --with-editable ../corporate-ai-sdk <command>` |

The health check prints `{"status":"ok"}`. With the server running, the docs are at `http://127.0.0.1:8000/docs`. The test command needs no running server or platform: tests call the app in memory and exit non-zero on any failure.

### SDK release

The banking API installs SDK release `0.2.0` from a wheel, as `../corporate-ai-sdk/docs/adr/0002-consumers-install-a-downloaded-release.md` decides. `scripts/download_sdk.py` reads the file name from the `corporate-ai-sdk` path in `[tool.uv.sources]` with `tomllib`, downloads it from the release repository `corporate-ai-sdk-release` with the AWS CLI and the session of `--profile` (without it, the AWS CLI's default, such as `AWS_PROFILE`), and prints `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`. It uses only the standard library, needs no token and no account ID, and prompts for nothing. Its inline metadata header (`# /// script`, `dependencies = []`) makes `uv run` start it in its own environment without installing the project, which would fail before the file exists. Keep that header and keep the script on the standard library. `uv sync` then installs that file, checking it against the SHA-256 in `uv.lock`; every other package comes from PyPI. Once downloaded, the file stays in `wheels/`, so installing and running need no AWS session.

| Case | Result |
| --- | --- |
| AWS CLI not installed | The download fails with `AWS CLI not found. Install AWS CLI 2.32 or later.` |
| Profile not created on this computer | The download fails with `The config profile (aws-tech-learn) could not be found`; run `aws login --profile aws-tech-learn` |
| No AWS session | The download fails with `NoCredentials: Unable to locate credentials` |
| Pinned version not in the release repository | The download fails with `ResourceNotFoundException`, `Package version not found in repo` |
| File not downloaded | `uv sync` and `uv run` fail with `failed to open file` and the path under `wheels/` |
| File altered | `uv sync --locked` fails with `Hash mismatch`, showing the expected and computed SHA-256 |

None of them falls back to PyPI.

To raise the pin, for example to `0.2.1`:

1. Change the version in the file name in `[tool.uv.sources]`: `corporate-ai-sdk = { path = "wheels/corporate_ai_sdk-0.2.1-py3-none-any.whl" }`.
2. Run `uv run scripts/download_sdk.py --profile aws-tech-learn`, then `uv lock`, which prints `Updated corporate-ai-sdk v0.2.0 -> v0.2.1`, then `uv sync` and every check.

The file name is the only pin. The dependency in `[project]` carries no version, because uv ignores a version constraint on a `path` source: `corporate-ai-sdk==0.2.1` with the `0.2.0` file locks `0.2.0` without an error. A new SDK release reaches the banking API only when the pin is raised.

To try SDK changes before they are released, run one command against the sibling folder with `uv run --with-editable ../corporate-ai-sdk <command>`, such as `uv run --with-editable ../corporate-ai-sdk pytest`. It changes no file, and the next plain `uv run` uses the pinned release again.

Port 8000 belongs to the banking API and 8001 to the platform, so both run at the same time. To run them together, start the platform in another terminal with `uv run uvicorn api.main:app --port 8001` in `../corporate-ai-platform`, as its `AGENTS.md` describes; each health check then answers on its own port, and the platform check prints `{"status":"ok"}`. With the platform stopped, the platform check answers `503` with `{"status":"unavailable"}` and the banking API's terminal shows `Platform health check failed:` with the SDK's error.

### Container

Day-to-day work runs without containers. The container shows the banking API as the pipeline and PROD will run it, and tests its image against the platform's.

Requires Docker Engine in a Colima virtual machine, with the `docker` CLI, `docker-buildx`, and the Compose plugin, set up as `../corporate-ai-platform/AGENTS.md` describes (Homebrew: `brew install colima docker docker-buildx docker-compose`). Docker Desktop is not used. Ready when `colima status` reports running and `docker compose version` prints a version. The SDK file must be downloaded first: the build copies `wheels/` and needs no AWS session.

| Purpose | Command |
| --- | --- |
| Start the engine | `colima start` (stop it with `colima stop`) |
| Start | `docker compose up -d --wait` |
| Status | `docker compose ps` |
| Logs | `docker compose logs -f banking-api` |
| Stop | `docker compose down` |
| Test with the platform's image | `docker compose --profile core up -d --wait` in `../corporate-ai-platform`, then Start here |

Start rebuilds the image from the current code (`pull_policy: build`) and returns once the health check on `/health` passes, about 1 second after the container starts; it exits non-zero if the API turns unhealthy. Status shows `Up ... (healthy)`. The service has no `depends_on` on the platform and is healthy without it: each repository starts and stops its own containers.

Compose sets `PLATFORM_BASE_URL` to `http://host.docker.internal:8001`. With Colima, `host.docker.internal` resolves to the Mac (`192.168.5.2`) inside every container, so the platform check reaches port 8001 on the Mac, whether the platform runs in its core profile or with `uv run`. With the platform stopped, the logs show `Platform health check failed: GET http://host.docker.internal:8001/health could not reach the platform: [Errno 111] Connection refused.`

| Case | Result |
| --- | --- |
| No `wheels/` folder | The build fails at `COPY wheels`: `"/wheels": not found` |
| `wheels/` without the pinned file | The build fails at `uv sync`: `failed to open file /app/wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl` |
| `uv.lock` out of step with `pyproject.toml` | The build fails at `uv sync --locked` |

The SDK wheel stays in the build stage: the runtime image holds `/app/.venv` only, no AWS variables, credentials, or account ID. Port 8000 is shared with the local `uv run uvicorn`; with Colima a taken port does not make `up` fail, and requests reach the other server, so stop it first.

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
- Consumes `corporate-ai-sdk` release `0.2.0`, downloaded from the private registry's release repository and pinned by file name: `PlatformClient(base_url).health()`, `HealthStatus`, and `PlatformError` with its subclasses, as the SDK's `AGENTS.md` describes. Through it, the platform's `GET /health`.

## Repository rules

- Banking business logic, banking workflows and tools, ownership checks, financial calculations, and the core banking simulator live here, never in `corporate-ai-platform` or `corporate-ai-sdk`.
- Every platform call goes through `corporate-ai-sdk`. Never call the platform with an HTTP library directly, and never import platform code. If the SDK lacks something, agree it in an SDK story first.
- The SDK comes only from a release in `corporate-ai-sdk-release`, pinned by its file name in `[tool.uv.sources]` and downloaded with `scripts/download_sdk.py`. Never pin a dev version, never commit `wheels/`, and never declare the registry as a uv index: its address holds the account ID. Raise the pin only in a reviewed change that runs every check.
- The sibling SDK folder is used only per command, with `uv run --with-editable ../corporate-ai-sdk`. Never commit a source that points at it.
- Routes that call the SDK are plain `def`, because the SDK blocks; FastAPI runs them in its thread pool. They catch `PlatformError` only, and log it on the module's logger at `WARNING`, never in the response.
- Tests replace `get_platform_client` with `app.dependency_overrides`, or point `PLATFORM_BASE_URL` at a stand-in server on `127.0.0.1`. They never need a running platform or the network. Tests of `scripts/download_sdk.py` point its `ROOT` at `tmp_path` and replace `shutil.which` and `subprocess.run`; they never call AWS.
- Customer identity comes from the token, never from model output or the request body.
- Financial calculations are deterministic and use `Decimal`; a model never does arithmetic.
- Python 3.12 only: `requires-python = ">=3.12,<3.13"`.
- Pyright runs in `strict` mode over `src/` and `tests/`. Ruff targets `py312`.
- Every behavior change adds or updates a test under `tests/`. Tests assert the status and the exact body or error location, and use synthetic data only.
- The test client needs `httpx2`, not `httpx`: Starlette builds `TestClient` on it, and with `httpx` Pyright strict cannot type the client.
- Add dependencies with `uv add` (or `uv add --dev`) so `pyproject.toml` and `uv.lock` change together.
- Uvicorn binds to `127.0.0.1`. Do not expose the API on the network locally. In the container it listens on `0.0.0.0`, which only the port Compose publishes on `127.0.0.1` reaches.
- `compose.yaml` starts and builds only this repository's services, publishes them on `127.0.0.1` only, and holds no secrets. Never build another repository from it; reach the platform through `host.docker.internal`.
- `/health` stays open without sign-in. Every banking endpoint is protected before it is exposed.
- No secrets, tokens, account IDs, addresses, or real data in Git: the repository is public.

## Specs

```text
.cursor/specs/
  00001-banking-api-bootstrap/spec.md   AI-00029, roadmap 01B.03
  00002-platform-check-through-sdk/spec.md   AI-00030, roadmap 01B.04
  00003-pinned-sdk-release/spec.md   AI-00031, roadmap 01B.14
  00004-banking-api-container/spec.md   AI-00032, roadmap 01B.05
```
