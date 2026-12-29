# Banking API

[![CI](https://github.com/Mangamicker/banking-api/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Mangamicker/banking-api/actions/workflows/ci.yml)

Banking backend of the Banking Contract Explainer and Process Navigator. It will hold the banking domain: workflows, banking tools, the core banking simulator, ownership checks, and financial calculations, and it calls the corporate AI platform through the corporate AI SDK.

Today it is a FastAPI application with a health endpoint and a check of the platform's health through the SDK.

## Prerequisites

The same steps work on macOS, Linux, and Windows. On Windows, use PowerShell; WSL is not needed.

- Git.
- [uv](https://docs.astral.sh/uv/getting-started/installation/): `curl -LsSf https://astral.sh/uv/install.sh | sh` on macOS and Linux, `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` on Windows. uv downloads Python 3.12 itself if the computer lacks it.
- [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) 2.32 or later, to download the corporate AI SDK: `brew install awscli` on macOS, `msiexec.exe /i https://awscli.amazonaws.com/AWSCLIV2.msi` on Windows, AWS's zip installer on Linux. `aws --version` must print `aws-cli/2.32` or later.
- Access to the project's AWS account with your AWS Builder ID. Without it, the SDK cannot be downloaded.

Running, testing, and checking the code need no cloud account or paid service. Only downloading the SDK needs an AWS session.

## Setup

From a new computer, clone the repository:

```bash
git clone https://github.com/Mangamicker/banking-api.git
cd banking-api
```

The corporate AI SDK comes from the project's private package registry. Sign in, then download the SDK release this repository pins:

```bash
aws login --profile aws-tech-learn
uv run scripts/download_sdk.py --profile aws-tech-learn
```

`aws login` opens the browser, where you sign in with your AWS Builder ID. The first time on a computer, it creates the profile `aws-tech-learn` and asks for a region: answer `us-east-2`. The session lasts up to 12 hours.

The download prints `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`. The `wheels/` folder is not committed. Then, from the repository root, install the dependencies into `.venv/`:

```bash
uv sync
```

The SDK is installed from the downloaded file, checked against the hash in `uv.lock`. Every other package comes from PyPI. From here on, nothing needs AWS until the pin changes. Check the install with `uv run pytest`.

### Updating the SDK

A new SDK release does not reach the banking API on its own. To move to it, change the version in the file name on the `corporate-ai-sdk` line under `[tool.uv.sources]` in `pyproject.toml`, then run `uv run scripts/download_sdk.py --profile aws-tech-learn`, `uv lock`, `uv sync`, and the checks below.

To try SDK changes that are not released yet, with the `corporate-ai-sdk` repository cloned next to this one, run a single command against it:

```bash
uv run --with-editable ../corporate-ai-sdk pytest
```

Nothing changes on disk, and the next `uv run` uses the pinned release again.

### Trying an SDK dev version

Every SDK branch push publishes a dev version, such as `0.2.1.dev44`. To try one on your computer, put it in the file name on the `corporate-ai-sdk` line under `[tool.uv.sources]`, for example `wheels/corporate_ai_sdk-0.2.1.dev44-py3-none-any.whl`, then:

```bash
uv run scripts/download_sdk.py --profile aws-tech-learn
uv lock
uv sync
```

The download comes from the registry's dev repository. When you are done, return to the release before committing:

```bash
git restore pyproject.toml uv.lock
uv sync
```

Never commit a dev pin: the pipeline can download releases only, so its checks fail.

## Run

```bash
uv run uvicorn api.main:app --reload --port 8000
```

The API listens on `http://127.0.0.1:8000`, only on this machine. The interactive docs are at `http://127.0.0.1:8000/docs`. Check that it is up:

```bash
curl -s http://127.0.0.1:8000/health
```

It prints `{"status":"ok"}`. In Windows PowerShell, write `curl.exe` instead of `curl`.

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

The banking API looks for the platform at `http://127.0.0.1:8001`. To use another address, set `PLATFORM_BASE_URL` when starting it, for example `PLATFORM_BASE_URL=http://127.0.0.1:8002 uv run uvicorn api.main:app --port 8000`. In PowerShell, set it first with `$env:PLATFORM_BASE_URL = "http://127.0.0.1:8002"`.

## Run in a container

Day-to-day work runs without containers, as above. The container runs the banking API as the pipeline and PROD will, and lets you test its image against the platform's.

It needs Docker Engine in Colima with the Compose plugin, set up as the platform's README describes (`brew install colima docker docker-buildx docker-compose` on the Mac), and the SDK file downloaded as in "Setup". Building the image needs no AWS session. Stop the local server on port 8000 first. Then:

```bash
colima start
docker compose up -d --wait
```

It builds the image `banking-api:local` from the current code and returns once the API is healthy. Check it:

```bash
docker compose ps
curl -s http://127.0.0.1:8000/health
```

The status shows `Up ... (healthy)`, and the health check prints `{"status":"ok"}`. Follow the logs with `docker compose logs -f banking-api`, and stop it with `docker compose down`.

The container looks for the platform on this Mac, on port 8001. To test both images, start the platform from its own folder, then the banking API from this one:

```bash
(cd ../corporate-ai-platform && docker compose --profile core up -d --wait)
docker compose up -d --wait
curl -s http://127.0.0.1:8000/platform/health
```

It prints `{"status":"ok"}`, and also when the platform runs with `uv run` instead. With the platform stopped, it answers `503` with `{"status":"unavailable"}`, while `/health` keeps answering. Stop each one from its own folder with `docker compose down`, adding `--profile core` for the platform.

## Checks

| Purpose | Command |
| --- | --- |
| Lint | `uv run ruff check .` and `uv run ruff format --check .` |
| Type check | `uv run pyright` |
| Test | `uv run pytest` |

Tests need no running server or platform: they call the app in memory.

## Continuous integration

Every pull request into `main` and every push to `main` runs the `CI` workflow on GitHub Actions. It signs in to AWS with a role that can only download SDK releases, downloads the pinned release, installs it, and checks it. Then it runs the lint, format, type, and test checks above, and checks the Terraform files' format and configuration. A failing check fails the run and names the step, and for tests the failing test. No access keys are stored: the workflow gets a short-lived session from GitHub's OIDC token. The role is defined in `infrastructure/terraform/`, as `AGENTS.md` describes.

Changes reach `main` only through a pull request whose checks passed, on a branch that is up to date with `main`. Nobody can push to `main` directly, force push to it, or delete it, the repository owner included, and pull requests are merged by squash. No approving review is needed.

See the results in the pull request's Checks tab, next to each commit on `main`, in the [Actions tab](https://github.com/Mangamicker/banking-api/actions/workflows/ci.yml), or in the badge at the top of this README. If the checks pass on your machine, they pass in CI.

<!-- CI check, do not merge -->
