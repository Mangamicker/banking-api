# Banking API container

Status: AUDITED

## Outcome

`docker compose up -d --wait`, from the banking API folder, builds the image `banking-api:local` from the current code and the downloaded SDK file, starts only the banking API on `127.0.0.1:8000`, and returns once its health check passes, whether the platform is running or not. The container reaches the platform at `http://host.docker.internal:8001`, so its `/platform/health` answers `200` with the platform's core profile or its local run up, and `503` with it stopped. `docker compose down` removes it and frees port 8000. The platform repository does not change.

## Out of scope

- A Compose file that starts both backends, or builds another repository; any change in `corporate-ai-platform`
- Other services (database, simulator, cache) and Compose profiles: each arrives with its first increment
- Building or publishing the image in a pipeline, Lambda Web Adapter, and the PROD compute: 01B.06 and 01B.07
- Containers against unreleased SDK changes, reloading on code changes, hardening flags (read-only root file system, dropped capabilities)
- Docker on Linux or Windows: `host.docker.internal` reaching the host's `127.0.0.1` is checked only with Colima on the Mac
- Any change to `src/`, `tests/`, `scripts/`, or the SDK pin

## Reference

- User story: `AI-00032` (`user-stories/AI-00032-banking-api-runs-in-its-own-container.md`), roadmap increment 01B.05
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23, "Local integration": one Compose file per repository, banking API on 8000, platform on 8001
- To mirror: `corporate-ai-platform:infrastructure/docker/Dockerfile`, `.dockerignore`, and `compose.yaml`, and its specs 00006 and 00007
- Checked on 2026-12-27 with Colima and Docker `29.5.2`: inside a container, `host.docker.internal` resolves to `192.168.5.2` with no Compose setting, and `GET http://host.docker.internal:8001/health` answered `{"status":"ok"}` from the platform's local run and from its core profile, and `Connection refused` with neither

## Contract

- Prerequisites, as in the platform's `AGENTS.md`: Colima with the `docker` CLI, `docker-buildx`, and the Compose plugin. Ready when `colima status` reports running and `docker compose version` prints a version. The SDK file is downloaded (`uv run scripts/download_sdk.py --profile aws-tech-learn`)
- `infrastructure/docker/Dockerfile`, the platform's two stages without the Lambda adapter:
  - Builder: `python:3.12-slim-trixie`, uv `0.13.1` from `ghcr.io/astral-sh/uv:0.13.1`, `UV_COMPILE_BYTECODE=1`, `UV_LINK_MODE=copy`, `UV_PYTHON_DOWNLOADS=never`. Copy `pyproject.toml`, `uv.lock`, and `wheels/`, run `uv sync --locked --no-dev --no-install-project`; then copy `README.md` and `src/`, run `uv sync --locked --no-dev --no-editable`
  - Runtime: `python:3.12-slim-trixie`, user `app` with UID `10001`, only `/app/.venv` copied, `PATH` with `/app/.venv/bin`, `PYTHONUNBUFFERED=1`, `USER 10001`, `EXPOSE 8000`, `CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]`
- `.dockerignore`: allowlist of `pyproject.toml`, `uv.lock`, `README.md`, `src`, and `wheels`, without `__pycache__` and `.DS_Store`
- `compose.yaml` at the repository root, project `name: banking-api`, one service, no profile:

| Key | Value | Why |
| --- | --- | --- |
| service | `banking-api` | |
| `build` | context `.`, dockerfile `infrastructure/docker/Dockerfile` | |
| `image` | `banking-api:local` | |
| `pull_policy` | `build` | Rebuilds on every `up`, so the container never runs stale code |
| `ports` | `"127.0.0.1:8000:8000"` | Reachable from this Mac only |
| `environment` | `PLATFORM_BASE_URL: http://host.docker.internal:8001` | The platform on this Mac, container or local run; not a secret |
| `healthcheck.test` | `["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]` | `/health` calls nothing, so the service is healthy without the platform |
| `healthcheck` timing | `interval: 10s`, `timeout: 3s`, `retries: 3`, `start_period: 10s`, `start_interval: 1s` | As the platform's |

- Commands, from the repository root:

| Purpose | Command |
| --- | --- |
| Start | `docker compose up -d --wait` |
| Status | `docker compose ps` |
| Logs | `docker compose logs -f banking-api` |
| Stop | `docker compose down` |
| Both images | `docker compose --profile core up -d --wait` in `../corporate-ai-platform`, then Start here |

## Rollout and rollback

Local only. To roll back, `docker compose down`, then delete `compose.yaml`, `.dockerignore`, and `infrastructure/`. The local run without containers is unchanged.

## Security

- The container runs as UID `10001`, and its port is published on `127.0.0.1` only. Uvicorn listens on `0.0.0.0` inside the container, which only the published port reaches
- No AWS session at build time: the SDK file is already downloaded. The wheel stays in the builder stage; the runtime image holds `/app/.venv` only, with no AWS variables, credentials, token, or account ID
- `compose.yaml` holds no secret; `PLATFORM_BASE_URL` is a local address

## Business rules

- No `depends_on` on the platform: each repository starts and stops on its own, and `/platform/health` reports the platform's state on each request
- The image installs exactly the locked SDK: `--locked` fails if `uv.lock` and `pyproject.toml` disagree, and the wheel's SHA-256 is checked as in a local install
- Without `wheels/`, the build fails at its `COPY`; with `wheels/` but without the pinned file, it fails at `uv sync` naming the file. Older files in `wheels/` enter the build context and are ignored
- Port 8000 is shared with the local `uv run uvicorn`. With Colima a taken port does not make `up` fail, and requests reach the other server: stop it first

## Acceptance checks

- With nothing on port 8000 or 8001, the start command builds and returns `0`; `docker compose ps` shows `banking-api` as `Up ... (healthy)`; `curl -s -w '\n%{http_code}\n' http://127.0.0.1:8000/health` prints `{"status":"ok"}` and `200`, and `/platform/health` prints `{"status":"unavailable"}` and `503`
- Platform's core profile started from its repository: `/platform/health` prints `{"status":"ok"}` and `200`. Platform stopped, then run locally with `uv run uvicorn api.main:app --port 8001`: `200` again. Stopped: `503`, the logs show `Platform health check failed:`, and `/health` stays `200`
- `docker compose exec banking-api python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())"` prints `Hello from corporate-ai-sdk 0.2.0`; `exec banking-api id -u` prints `10001`; `port banking-api 8000` prints `127.0.0.1:8000`, and `curl` to the Mac's LAN address on port 8000 fails to connect
- The image has no `AWS_` variable in `docker image inspect`, no SDK wheel, and, searched in `docker export` of a container, no account ID
- In a temporary copy: without `wheels/`, the build fails at the `COPY`; with an empty `wheels/`, it fails naming `wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`
- After the stop command, `docker ps -a` lists no `banking-api` container and `lsof -nP -iTCP:8000 -sTCP:LISTEN` prints nothing. The platform's core profile still starts and stops on its own
- Ruff lint, Ruff format, Pyright strict, and Pytest exit `0`. Every command in `AGENTS.md` and `README.md` runs as written

## Files

- `infrastructure/docker/Dockerfile`, `.dockerignore`, `compose.yaml`: new
- `AGENTS.md`: `infrastructure/docker/`, `.dockerignore`, and `compose.yaml` in Current folders; a Container section with the prerequisites and the commands above; the Uvicorn rule names the container exception; this spec in the tree
- `README.md`: a "Run in a container" section with the prerequisites, the four commands, and testing both images
- `.cursor/specs/00003-pinned-sdk-release/spec.md`: its commit `dc91cd5` and push
- Workspace: `PROGRESS.md`

## Approach

1. Spec 00003 is `AUDITED`, committed as `dc91cd5`, and pushed.
2. Stop any local server on ports 8000 and 8001; Colima is running.
3. Write the Dockerfile and `.dockerignore`, then `compose.yaml`; start it and run the checks with the platform stopped, in its core profile, and run locally.
4. Run the image, failure, and cleanup checks, then the repository's checks.
5. Update `AGENTS.md` and the README, run each documented command as written, and leave the changes for review. After your audit, commit with `create-commit` and push to `main`, which has no ruleset until 01B.06.

## Results

Recorded on 2026-12-27, on the Mac, with Colima, Docker `29.10.1` (server `29.5.2`), and Docker Compose `5.8.1`.

- With nothing on ports 8000 and 8001, `docker compose up -d --wait` built `banking-api:local` (227 MB) and returned `0`; `ps` showed `Up 1 second (healthy)` and `127.0.0.1:8000->8000/tcp`; `/health` gave `{"status":"ok"}` `200`, and `/platform/health` `{"status":"unavailable"}` `503`
- `/platform/health` with the platform's core profile: `{"status":"ok"}` `200`. With the platform's `uv run` on port 8001: `200`. Stopped: `503`, the log `Platform health check failed: GET http://host.docker.internal:8001/health could not reach the platform: [Errno 111] Connection refused.`, and `/health` still `200`
- In the container: `hello()` printed `Hello from corporate-ai-sdk 0.2.0`, `id -u` printed `10001`, `port` printed `127.0.0.1:8000`; `curl` to the Mac's LAN address on port 8000 failed to connect, exit `7`
- Image: `Config.Env` holds `PATH`, `LANG`, `GPG_KEY`, `PYTHON_VERSION`, `PYTHON_SHA256`, and `PYTHONUNBUFFERED`, no `AWS_` variable; the only `.whl` file is the base image's `ensurepip/_bundled/pip-25.0.1-py3-none-any.whl`, no SDK wheel and no `.aws/` folder; the account ID matched `0` times in the container's `docker export`
- In a temporary copy: without `wheels/`, the build failed with `"/wheels": not found`, exit `1`; with an empty `wheels/`, `uv sync` failed with `failed to open file /app/wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`, exit `1`
- After `docker compose down`, `docker ps -a` listed no container and nothing listened on port 8000. The platform's core profile started and stopped on its own in every check
- Ruff lint `All checks passed!`, Ruff format `15 files already formatted`, Pyright strict `0 errors`, Pytest `21 passed`
- The README's commands, run as written, gave the results above, including both images together. `git status` in `corporate-ai-platform` and `corporate-ai-sdk`: no changes
- Audited on 2026-12-27; committed as `b5b0117` and pushed to `main`; `git ls-remote origin main` matched `HEAD`
