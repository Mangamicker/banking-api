# Pinned SDK release

Status: AUDITED

## Outcome

The banking API installs SDK release `0.2.0` from a wheel that `uv run scripts/download_sdk.py --profile aws-tech-learn` downloads from `corporate-ai-sdk-release` with that AWS session, into the ignored folder `wheels/`. The same commands work on macOS, Linux, and Windows PowerShell, without WSL. `uv.lock` records the file's relative path and SHA-256, and every other package from PyPI. No committed file holds the registry address, the account ID, or a token. `uv run --with-editable ../corporate-ai-sdk <command>` still runs one command against the sibling SDK. Every check passes against the release, and `/platform/health` behaves as before.

## Out of scope

- ADR 0002 and the SDK's docs: `corporate-ai-sdk:.cursor/specs/00008-consumers-install-a-downloaded-release/spec.md`
- The pipeline's read-only role and running the download in CI: 01B.06. The container image: 01B.05
- Automatic pin upgrades and the compatibility matrix: 14.15
- Any change to `src/`, the existing tests, the SDK's code, or the platform
- Running the checks on Linux or Windows in CI: the commands are written for them, but run here only on the Mac

## Reference

- User story: `AI-00031` (`user-stories/AI-00031-banking-api-installs-the-pinned-sdk-release.md`), roadmap increment 01B.14
- `corporate-ai-sdk:docs/adr/0002-consumers-install-a-downloaded-release.md`, created by the SDK spec above
- Release `0.2.0`: `corporate_ai_sdk-0.2.0-py3-none-any.whl`, SHA-256 `ea2c4490dd9242221d69ccc2b8bf94c5946c77a00f6c8d310f91b584c08b2a12`, published by SDK push run #39
- Prerequisites to mirror: `aws login --profile aws-tech-learn` and region `us-east-2`, as in `corporate-ai-sdk:AGENTS.md`

## Contract

- `pyproject.toml`: dependency `corporate-ai-sdk`, with no version; `[tool.uv.sources]` `corporate-ai-sdk = { path = "wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl" }`, replacing the editable source. The file name is the only pin
- `uv.lock`: `source = { path = "wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl" }` with the SHA-256 above
- `.gitignore`: `wheels/`
- `scripts/download_sdk.py`, standard library only, with the inline metadata header `# /// script`, `requires-python = ">=3.12"`, `dependencies = []`, so `uv run` starts it without installing the project. Optional `--profile <name>`, passed to the AWS CLI; without it, the AWS CLI's default. It reads the wheel's file name and version from the `corporate-ai-sdk` path in `[tool.uv.sources]` with `tomllib`, finds `aws` with `shutil.which`, and runs `aws codeartifact get-package-version-asset --region us-east-2 --domain corporate-ai --repository corporate-ai-sdk-release --format pypi --package corporate-ai-sdk --package-version <version> --asset <file> <root>/wheels/<file> [--profile <name>]`. Prints `Downloaded wheels/<file>`. Exits `1` with `No corporate-ai-sdk wheel is pinned in pyproject.toml.` or `AWS CLI not found. Install AWS CLI 2.32 or later.`, or with the AWS CLI's exit code and error
- Commands, from the repository root, identical on every operating system:

| Purpose | Command |
| --- | --- |
| Sign in | `aws login --profile aws-tech-learn` |
| Download the SDK | `uv run scripts/download_sdk.py --profile aws-tech-learn` |
| Install | `uv sync` |
| One command against the sibling SDK | `uv run --with-editable ../corporate-ai-sdk <command>` |

- Raise the pin: change the version in the file name in `[tool.uv.sources]`, run the download, `uv lock`, `uv sync`, and the checks

## Data model

N/A. No storage.

## Security

- The script passes no `--domain-owner`, prints no address, and needs no token: the AWS CLI signs the call with the session. Its AWS output is discarded; the checked errors hold no account ID
- `wheels/` is never committed. `uv sync --locked` rejects a downloaded file whose SHA-256 differs from the lock
- The repository stays free of account IDs, addresses, ARNs, and tokens, as `AGENTS.md` already requires

## Business rules

- Only the release repository: the script names `corporate-ai-sdk-release` and nothing else. Dev versions are never pinned
- The pin is the file name. uv ignores a version constraint on a `path` source, so the dependency carries none: a second copy of the version could only drift from the file
- `uv sync` and `uv run` without the downloaded file fail naming `wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`. Run the download first, once per new pin
- A new SDK release changes nothing here until the pin is raised. Older files left in `wheels/` are ignored
- `--with-editable` applies to that one command only, and changes no file; the next plain `uv run` uses the release again
- The script runs without prompts, so 01B.06 runs it after signing in with its own role
- The script works from any folder: paths come from its own location, never from the current folder

## Acceptance checks

- `rm -rf wheels .venv`, signed in: the download prints `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl` with the SHA-256 above; `uv sync` installs it; `uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())"` prints `Hello from corporate-ai-sdk 0.2.0` from `.venv`
- `uv run scripts/download_sdk.py` creates no `.venv/`. Without the AWS CLI on `PATH`, it fails with `AWS CLI not found`; with an unknown profile, with the AWS CLI's `could not be found`
- `tests/unit/test_download_sdk.py`, with no AWS: the pin's file name and version; a missing, sibling, or foreign pin raising `PinError`; the exact command, the `wheels/` folder, and the printed line; `--profile` passed last; the AWS CLI's exit code returned without the printed line; a missing AWS CLI
- `uv.lock` records the SDK's path and hash, and `registry = "https://pypi.org/simple"` for every other package
- With a session, `git grep` for the account ID finds no file in the repository, `git check-ignore wheels/x` matches, and no address or token is in any file
- Without a session (`AWS_PROFILE=` and empty AWS config), the download fails with `NoCredentials`. With the pin set to `9.9.9` in a temporary copy, it fails with `ResourceNotFoundException`. Without the file, `uv sync` names it. With an altered but valid wheel, `uv sync --locked` reports the hash mismatch
- Raising the pin, in a temporary copy, to `0.2.1` from the SDK spec's release: download, `uv lock`, and the tests pass. The repository stays on `0.2.0`
- `uv run --with-editable ../corporate-ai-sdk python -c "import corporate_ai_sdk; print(corporate_ai_sdk.__file__)"` prints the sibling's `src/` path; the plain `uv run` prints `.venv`; `git status` shows no change
- Ruff lint, Ruff format, Pyright strict, and Pytest pass against the release. Live: `/platform/health` gives `200` `{"status":"ok"}` with the platform running and `503` `{"status":"unavailable"}` with it stopped
- `git status` in `corporate-ai-platform` shows no change. Every command in `AGENTS.md` and `README.md` runs as written

## Files

- `.gitignore`: `wheels/`
- `pyproject.toml`, `uv.lock`: the pin and its path source; `scripts/` in Ruff's `src`, Pytest's `pythonpath`, and Pyright's `include` and `extraPaths` (with `src`, which Pyright stops adding on its own once `extraPaths` is set)
- `scripts/download_sdk.py`: new
- `tests/unit/test_download_sdk.py`: new
- `AGENTS.md`: `scripts/` in Current folders; the prerequisites and the commands above; Contracts consume release `0.2.0` from a downloaded wheel; rules on the download, raising the pin, and `--with-editable`, replacing the editable-source rule; this spec in the tree
- `README.md`: the same steps for a human reader, from a new computer on macOS, Linux, or Windows: installing Git, uv, and the AWS CLI, cloning, signing in, downloading, and installing
- `.cursor/specs/00002-platform-check-through-sdk/spec.md`: its commit and push results
- Workspace: `PROGRESS.md`

## Approach

1. `corporate-ai-sdk:.cursor/specs/00008-consumers-install-a-downloaded-release/spec.md` is `AUDITED`.
2. Add `wheels/` to `.gitignore`, write the script, and run it.
3. Replace the editable source with the pin, `uv lock`, `uv sync`, and check the lock.
4. Run the offline checks, the failure checks, the pin raise in a copy, `--with-editable`, and the live check.
5. Update `AGENTS.md` and the README, then run each documented command as written.
6. Leave the changes for review. After your audit, commit with `create-commit` and push to `main`, which has no ruleset until 01B.06.

## Results

Recorded on 2026-12-27, on the Mac, with uv `0.13.1`, AWS CLI `2.43.5`, and CPython `3.12.8`.

- The SDK spec 00008 was `AUDITED` and merged as `6617968`; push run #46 released `0.2.1`, and the release repository lists `0.1.1`, `0.2.0`, and `0.2.1`
- From `rm -rf wheels .venv`: the download printed `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`, SHA-256 `ea2c4490dd9242221d69ccc2b8bf94c5946c77a00f6c8d310f91b584c08b2a12`; `uv sync` installed it; `hello()` printed `Hello from corporate-ai-sdk 0.2.0` from `.venv/lib/python3.12/site-packages`
- `uv.lock`: the SDK as `source = { path = "wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl" }` with that SHA-256, the project as `editable = "."`, and 28 packages from `https://pypi.org/simple`, no other registry
- Deviation: with `corporate-ai-sdk==0.2.1` in the dependency and the `0.2.0` file, `uv lock` succeeded and locked `0.2.0`, so uv ignores a version constraint on a `path` source. The dependency now carries no version; `uv lock` left `uv.lock` unchanged. ADR 0002 and spec 00008 in the SDK still say the dependency names `==<release>` and that a mismatch fails `uv lock`: correct both in the next SDK pull request
- Failures, each in a temporary copy: no session gave `NoCredentials: Unable to locate credentials`, exit `253`, no file left; the pin `9.9.9` gave `ResourceNotFoundException`, `Package version not found in repo`, exit `254`; no file gave `failed to open file` with the path, exit `2`; an altered valid wheel gave `Hash mismatch`, expected `ea2c4490...`, computed `df28e4ea...`, exit `1`. No message held the account ID
- Raising the pin in a copy: the download fetched `0.2.1`, `uv lock` printed `Updated corporate-ai-sdk v0.2.0 -> v0.2.1`, `hello()` printed `0.2.1`, and `13 passed`
- `uv run --with-editable ../corporate-ai-sdk` imported `corporate-ai-sdk/src/corporate_ai_sdk/__init__.py` and printed `0.2.1`; the next plain `uv run` imported `.venv` and printed `0.2.0`; `uv run --with-editable ../corporate-ai-sdk pytest` gave `13 passed`; `git status` showed no change from it
- Checks against the release: Ruff lint `All checks passed!`, Ruff format `12 files already formatted`, Pyright strict `0 errors`, Pytest `13 passed`
- Live, banking API on 8000 and platform on 8001: `/platform/health` gave `200` `{"status":"ok"}`; with the platform stopped, `503` `{"status":"unavailable"}` and the warning with `Connection refused`; `/health` stayed `200`
- With a session, the account ID and any `d.codeartifact` address are in no tracked or new file; `git check-ignore` matches `wheels/`. `git status` in `corporate-ai-platform` and `corporate-ai-sdk`: no changes
- Audit change: the Bash script `scripts/download-sdk.sh` became `scripts/download_sdk.py` with `--profile`, so the same commands run on macOS, Linux, and Windows PowerShell without WSL, `sed`, `cut`, or `export`
- From `rm -rf wheels .venv`, with `AWS_PROFILE` unset: `uv run scripts/download_sdk.py --profile aws-tech-learn` printed `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl` and created no `.venv/`; the file's SHA-256 was `ea2c4490...` again; `uv sync` installed it and `hello()` printed `0.2.0` from `.venv`. Run from `/tmp` with the script's full path, it downloaded into the repository's `wheels/`
- Script failures: profile `nope` gave `The config profile (nope) could not be found`, exit `255`; an empty AWS config gave `NoCredentials`, exit `253`; a `PATH` without `aws` gave `AWS CLI not found. Install AWS CLI 2.32 or later.`, exit `1`; the pin `9.9.9` in a copy gave `ResourceNotFoundException`, exit `254`. No message held the account ID
- Pyright: setting `extraPaths = ["scripts"]` alone made it resolve `api` from `.venv` and report missing stubs; `extraPaths = ["src", "scripts"]` fixed it
- Checks after the change: Ruff lint `All checks passed!`, Ruff format `14 files already formatted`, Pyright strict `0 errors`, Pytest `21 passed` (8 new)
- Not run on Linux or Windows: no such machine here
- Audited on 2026-12-27; committed as `dc91cd5` and pushed to `main`; `git ls-remote origin main` matched `HEAD`
