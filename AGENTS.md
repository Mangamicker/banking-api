# AGENTS.md

Instructions for `banking-api`. Rules shared by every repository live in the workspace `AGENTS.md`; this file covers only this repository.

## Responsibility

The banking domain behind the Banking Contract Explainer and Process Navigator: banking workflows, banking tools, the core banking simulator, ownership checks, and financial calculations. It is the first consumer of the corporate AI platform, which it calls through `corporate-ai-sdk`.

Owned artifacts: the banking API and its public OpenAPI document.

## Current folders

```text
banking-api/
  .cursor/specs/      Specs for this repository
  .github/workflows/
    ci.yml            Workflow `CI`: job `checks` downloads the pinned SDK release with the pipeline's role, installs it, and runs every check; required by the `main` ruleset
  src/api/            FastAPI application (`api.main:app`)
    health.py         `GET /health` router and `HealthResponse`
    platform.py       `GET /platform/health` router, `PlatformHealthResponse`, and `get_platform_client()`
  infrastructure/docker/
    Dockerfile        Two-stage image `banking-api:local`: installs the locked dependencies and the downloaded SDK wheel, runs Uvicorn on port 8000 as UID 10001
  infrastructure/terraform/
                      Root module: the pipeline's role `banking-api-sdk-reader`; state in the platform's bucket; `.terraform.lock.hcl` committed
  scripts/
    download_sdk.py   Downloads the SDK version pinned in `pyproject.toml` into `wheels/`; a uv script with inline metadata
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

The banking API installs SDK release `0.2.0` from a wheel, as `../corporate-ai-sdk/docs/adr/0002-consumers-install-a-downloaded-release.md` decides. `scripts/download_sdk.py` reads the file name from the `corporate-ai-sdk` path in `[tool.uv.sources]` with `tomllib`, downloads it from the release repository `corporate-ai-sdk-release`, or from `corporate-ai-sdk-dev` when the version ends in `.devN` (see "Trying a dev version"), with the AWS CLI and the session of `--profile` (without it, the AWS CLI's default, such as `AWS_PROFILE`), and prints `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`. It uses only the standard library, needs no token and no account ID, and prompts for nothing. Its inline metadata header (`# /// script`, `dependencies = []`) makes `uv run` start it in its own environment without installing the project, which would fail before the file exists. Keep that header and keep the script on the standard library. `uv sync` then installs that file, checking it against the SHA-256 in `uv.lock`; every other package comes from PyPI. Once downloaded, the file stays in `wheels/`, so installing and running need no AWS session.

| Case | Result |
| --- | --- |
| AWS CLI not installed | The download fails with `AWS CLI not found. Install AWS CLI 2.32 or later.` |
| Profile not created on this computer | The download fails with `The config profile (aws-tech-learn) could not be found`; run `aws login --profile aws-tech-learn` |
| No AWS session | The download fails with `NoCredentials: Unable to locate credentials` |
| Pinned version not in its repository, such as a deleted dev version | The download fails with `ResourceNotFoundException`, `Package version not found in repo`, and exit code `254` |
| File not downloaded | `uv sync` and `uv run` fail with `failed to open file` and the path under `wheels/` |
| File altered | `uv sync --locked` fails with `Hash mismatch`, showing the expected and computed SHA-256 |

None of them falls back to PyPI.

To raise the pin, for example to `0.2.1`:

1. Change the version in the file name in `[tool.uv.sources]`: `corporate-ai-sdk = { path = "wheels/corporate_ai_sdk-0.2.1-py3-none-any.whl" }`.
2. Run `uv run scripts/download_sdk.py --profile aws-tech-learn`, then `uv lock`, which prints `Updated corporate-ai-sdk v0.2.0 -> v0.2.1`, then `uv sync` and every check.

The file name is the only pin. The dependency in `[project]` carries no version, because uv ignores a version constraint on a `path` source: `corporate-ai-sdk==0.2.1` with the `0.2.0` file locks `0.2.0` without an error. A new SDK release reaches the banking API only when the pin is raised.

To try SDK changes before they are released, run one command against the sibling folder with `uv run --with-editable ../corporate-ai-sdk <command>`, such as `uv run --with-editable ../corporate-ai-sdk pytest`. It changes no file, and the next plain `uv run` uses the pinned release again.

### Trying a dev version

A dev version from the SDK pipeline, such as `0.2.1.dev44`, is tried on this computer only, signed in with `aws-tech-learn`. The SDK's `AGENTS.md` lists them under "Dev versions from the pipeline".

1. Change the file name in `[tool.uv.sources]`: `corporate-ai-sdk = { path = "wheels/corporate_ai_sdk-0.2.1.dev44-py3-none-any.whl" }`.
2. Run `uv run scripts/download_sdk.py --profile aws-tech-learn`, which downloads it from `corporate-ai-sdk-dev`, then `uv lock`, which prints `Updated corporate-ai-sdk v0.2.0 -> v0.2.1.dev44`, then `uv sync`. Run the checks and, if needed, the container.
3. Return to the release before committing: `git restore pyproject.toml uv.lock && uv sync`.

Never commit a dev pin. The pipeline's role reads releases only, so a pull request with a dev pin fails at Download SDK with `AccessDeniedException`.

### Next to the platform

Port 8000 belongs to the banking API and 8001 to the platform, so both run at the same time. To run them together, start the platform in another terminal with `uv run uvicorn api.main:app --port 8001` in `../corporate-ai-platform`, as its `AGENTS.md` describes; each health check then answers on its own port, and the platform check prints `{"status":"ok"}`. With the platform stopped, the platform check answers `503` with `{"status":"unavailable"}` and the banking API's terminal shows `Platform health check failed:` with the SDK's error.

### Terraform

Requires Terraform `1.17` or a later 1.x (`brew tap hashicorp/tap && brew install hashicorp/tap/terraform`). Ready when `terraform version` prints it.

| Purpose | Command |
| --- | --- |
| Terraform format | `terraform fmt -check -recursive -diff infrastructure/terraform` |
| Terraform init | `terraform -chdir=infrastructure/terraform init -backend=false -input=false -lockfile=readonly` |
| Terraform validate | `terraform -chdir=infrastructure/terraform validate` |
| Refresh the lock file (after a provider change) | `terraform -chdir=infrastructure/terraform providers lock -platform=darwin_arm64 -platform=linux_amd64` |

None needs AWS credentials, except that in a working copy already initialized against the store, the offline init still contacts S3 and fails without a session; sign in first, or delete `infrastructure/terraform/.terraform/`. Format prints each unformatted file with its diff and exits non-zero. Init fails if `.terraform.lock.hcl` does not match `versions.tf`.

Plan and apply run only from the Mac, signed in; never from the pipeline and never with access keys:

| Purpose | Command |
| --- | --- |
| Sign in | `aws login --profile aws-tech-learn`, then `export AWS_PROFILE=aws-tech-learn` |
| Init against the store | `terraform -chdir=infrastructure/terraform init -input=false -lockfile=readonly -backend-config="bucket=corporate-ai-platform-tfstate-$(aws sts get-caller-identity --query Account --output text)"` |
| Plan | `terraform -chdir=infrastructure/terraform plan` |
| Apply | `terraform -chdir=infrastructure/terraform apply` |

The state lives in the platform's bucket under the key `banking-api/terraform.tfstate`, locked with a lock file. The plan prints `No changes.` today. Plan output shows the account ID in ARNs: pipe it through `sed -E 's/[0-9]{12}/<account-id>/g'` before sharing anything. A second run while the state is locked fails with `Error acquiring the state lock`; the platform's `AGENTS.md` explains `force-unlock`.

### Pipeline role

`banking-api-sdk-reader` trusts GitHub OIDC tokens through the provider the platform owns, when `aud` is `sts.amazonaws.com` and `sub` is exactly `repo:Mangamicker@102830288/banking-api@1497152508:pull_request` (pull requests into `main`) or `...:ref:refs/heads/main` (pushes to `main`). Pushes to other branches, tags, environments, and forks cannot assume it. Its inline policy `read-sdk-releases` allows only `codeartifact:GetPackageVersionAsset` on `corporate-ai-sdk` in `corporate-ai-sdk-release`: no dev versions, token, listing, publishing, or deleting. Sessions last 15 minutes.

| Purpose | Command |
| --- | --- |
| Inspect the role | `aws iam get-role --role-name banking-api-sdk-reader --query Role.AssumeRolePolicyDocument.Statement[0].Condition`, `aws iam get-role-policy --role-name banking-api-sdk-reader --policy-name read-sdk-releases --query PolicyDocument \| sed -E 's/[0-9]{12}/<account-id>/g'` |
| Store the role's ARN after an apply | `terraform -chdir=infrastructure/terraform output -raw sdk_reader_role_arn \| gh secret set AWS_SDK_READER_ROLE_ARN` |

`AWS_SDK_READER_ROLE_ARN` is a repository secret only so that GitHub masks the account ID in public logs; it is not a credential. Pipe it as above so the ARN is never printed.

### Continuous integration

`.github/workflows/ci.yml`, workflow `CI`, runs the job `checks` on every pull request into `main` and every push to `main`, with no path filters, on `ubuntu-24.04`. Pushes to other branches run nothing until a pull request is open. The ruleset on `main` requires this job.

| Step | What it does |
| --- | --- |
| Checkout, Set up uv | The commit, and uv `0.13.1` with its cache |
| Sign in to AWS | Assumes `banking-api-sdk-reader` from `AWS_SDK_READER_ROLE_ARN` for 15 minutes, masking the account ID in every later line |
| Download SDK | `uv run scripts/download_sdk.py`, with the role's session |
| Install | `uv sync --locked` |
| Check SDK | Prints the installed SDK's `hello()`, today `Hello from corporate-ai-sdk 0.2.0` |
| Lint, Format, Type check, Test | The commands in the Commands table |
| Set up Terraform | Terraform `1.17.3`, wrapper off |
| Terraform format, Terraform init, Terraform validate | The commands in the Terraform table, with no AWS session for Terraform |

The first failing step fails the job and later steps show as skipped. `--locked` fails the run when `uv.lock` does not match `pyproject.toml`. A dev pin fails at Download SDK with `AccessDeniedException` and the account ID shown as `***`.

Results show in the pull request's Checks tab and merge box, as the commit status on `main`, in the repository's Actions tab, and in the README badge. From the terminal: `gh run list --workflow ci.yml` and `gh run view <run-id> --log-failed`. Opening a pull request that changes `.github/workflows/` with `gh` needs the `workflow` token scope (`gh auth refresh -h github.com -s workflow`).

### Changing main

The repository ruleset `main` protects the default branch, with no bypass, for the owner too:

- Changes reach `main` only through a pull request, merged by squash, with no approving review required.
- The `checks` job from GitHub Actions must pass, on a branch that is up to date with `main`.
- Direct pushes, force pushes, and deleting `main` are rejected.

The flow for every change:

```bash
git switch -c <branch>
# commit with the create-commit skill
git push -u origin <branch>
# open the pull request with the create-pull-request skill
gh pr checks --watch
gh pr merge --squash --delete-branch
git switch main && git pull --ff-only
```

A pull request that falls behind `main` must be updated (`gh pr update-branch`) and pass `checks` again before it merges. Unlike the SDK, nothing raises a version per pull request: the banking API publishes no package. Read the ruleset with `gh api repos/Mangamicker/banking-api/rulesets`; its settings are recorded in spec 00006. If GitHub Actions is down nothing merges; the only escape hatch is setting the ruleset's enforcement to `disabled`, and turning it back on afterwards.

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
- Consumes the platform's GitHub OIDC provider and Terraform state bucket, read with a data source and given at init.
- Consumes `corporate-ai-sdk` release `0.2.0`, downloaded from the private registry's release repository and pinned by file name: `PlatformClient(base_url).health()`, `HealthStatus`, and `PlatformError` with its subclasses, as the SDK's `AGENTS.md` describes. Through it, the platform's `GET /health`.

## Repository rules

- Banking business logic, banking workflows and tools, ownership checks, financial calculations, and the core banking simulator live here, never in `corporate-ai-platform` or `corporate-ai-sdk`.
- Every platform call goes through `corporate-ai-sdk`. Never call the platform with an HTTP library directly, and never import platform code. If the SDK lacks something, agree it in an SDK story first.
- The SDK comes only from a release in `corporate-ai-sdk-release`, pinned by its file name in `[tool.uv.sources]` and downloaded with `scripts/download_sdk.py`. Dev versions are tried only on a developer's computer: never commit a dev pin or `wheels/`, and never declare the registry as a uv index: its address holds the account ID. Raise the pin only in a reviewed change that runs every check.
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
- Terraform plan and apply run only from the Mac with `aws login`. The platform owns the GitHub OIDC provider and the state bucket; this module only reads the provider and keeps its state under its own key.
- The pipeline's role stays read-only on SDK releases. Any new permission or trusted `sub` needs its own reviewed spec.
- `ci.yml` keeps `pull_request` (never `pull_request_target`), `contents: read`, `id-token: write` only on the job that signs in, and every action pinned to a full commit SHA with its version in a comment.
- `ci.yml` runs exactly the commands in this file: when one changes here, change it there in the same commit. uv stays `0.13.1` and Terraform `1.17.3` in both.
- Never add path filters to `ci.yml` or rename the `checks` job: a required check that does not run blocks every pull request.
- `/health` stays open without sign-in. Every banking endpoint is protected before it is exposed.
- No secrets, tokens, account IDs, addresses, or real data in Git: the repository is public.

## Specs

```text
.cursor/specs/
  00001-banking-api-bootstrap/spec.md   AI-00029, roadmap 01B.03
  00002-platform-check-through-sdk/spec.md   AI-00030, roadmap 01B.04
  00003-pinned-sdk-release/spec.md   AI-00031, roadmap 01B.14
  00004-banking-api-container/spec.md   AI-00032, roadmap 01B.05
  00005-pipeline-sdk-reader-role/spec.md   AI-00033, roadmap 01B.06
  00006-ci-checks/spec.md   AI-00034, roadmap 01B.06
```
