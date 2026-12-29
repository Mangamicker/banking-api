# Pipeline SDK reader role

Status: AUDITED

## Outcome

The role `banking-api-sdk-reader`, defined in `infrastructure/terraform/` and applied from the Mac, lets only this repository's pull request runs and pushes to `main` download SDK releases, and nothing else. The workflow `CI` signs in with it through GitHub OIDC, runs `uv run scripts/download_sdk.py`, installs with `uv sync --locked`, and prints `Hello from corporate-ai-sdk 0.2.0`. `download_sdk.py` downloads a `.devN` pin from `corporate-ai-sdk-dev` with a developer's own session, so dev versions are tried locally; in the pipeline, the role is refused, so a pull request with a dev pin fails at the download.

## Out of scope

- Lint, format, type, test, and Terraform checks in the pipeline, and the `main` ruleset: spec 00006
- The container image in the pipeline, the deployment role, and PROD: 01B.07
- Any change in `corporate-ai-platform`, `corporate-ai-sdk`, or the registry; any change to `src/` or `tests/` other than the script's tests

## Reference

- User story: `AI-00033` (`user-stories/AI-00033-banking-api-pipeline-downloads-the-pinned-sdk.md`), roadmap increment 01B.06
- `corporate-ai-sdk:docs/adr/0001-sdk-package-registry.md`, access model: each consumer's pipeline role reads the release repository only, in that consumer's Terraform
- To mirror: `corporate-ai-sdk:infrastructure/terraform/` (pins, backend, OIDC data source, trust conditions) and the SDK workflow's Checkout, Set up uv, and Sign in to AWS steps with their SHAs
- Checked on 2026-12-28: owner ID `102830288`, repository ID `1497152508`, immutable OIDC subject prefix `repo:Mangamicker@102830288/banking-api@1497152508`; no repository secrets and no rulesets. The [CodeArtifact permissions reference](https://docs.aws.amazon.com/codeartifact/latest/ug/auth-and-access-control-permissions-reference.html) maps `GetPackageVersionAsset` to `codeartifact:GetPackageVersionAsset` on the package ARN. The dev repository holds versions such as `0.2.1.dev44`, file `corporate_ai_sdk-0.2.1.dev44-py3-none-any.whl`

## Contract

- `infrastructure/terraform/`, a root module with the SDK's pins:
  - `versions.tf`: Terraform `~> 1.17`, AWS provider `~> 6.75`. `providers.tf`: `aws` with `region = var.aws_region`. `variables.tf`: `aws_region`, default `us-east-2`
  - `backend.tf`: S3 backend in the platform's state bucket, key `banking-api/terraform.tfstate`, region `us-east-2`, `use_lockfile = true`, `encrypt = true`; bucket given at init
  - `github_oidc.tf`: `data "aws_iam_openid_connect_provider" "github"` for `https://token.actions.githubusercontent.com`; `data "aws_caller_identity"`; role `banking-api-sdk-reader`, `max_session_duration = 3600`, trusting `sts:AssumeRoleWithWebIdentity` from that provider when `aud` `StringEquals` `sts.amazonaws.com` and `sub` `StringEquals` either `repo:Mangamicker@102830288/banking-api@1497152508:pull_request` or `...:ref:refs/heads/main`
  - Inline policy `read-sdk-releases`: one statement, `codeartifact:GetPackageVersionAsset` on `arn:aws:codeartifact:<region>:<account>:package/corporate-ai/corporate-ai-sdk-release/pypi//corporate-ai-sdk`
  - `outputs.tf`: `sdk_reader_role_arn`, `sensitive = true`. `.terraform.lock.hcl` for `darwin_arm64` and `linux_amd64`, committed
- Repository secret `AWS_SDK_READER_ROLE_ARN`, set with `terraform -chdir=infrastructure/terraform output -raw sdk_reader_role_arn | gh secret set AWS_SDK_READER_ROLE_ARN`
- `.github/workflows/ci.yml`, workflow `name: CI`, triggers `pull_request` into `main` and `push` to `main`, no path filters, `permissions: contents: read`. Job `checks`, `ubuntu-24.04`, `timeout-minutes: 10`, `permissions: contents: read, id-token: write`:

| Step | Uses or runs |
| --- | --- |
| Checkout | `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`, `persist-credentials: false` |
| Set up uv | `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`, `version: "0.13.1"`, `enable-cache: true` |
| Sign in to AWS | `aws-actions/configure-aws-credentials@dc15517bef6b1d2dbba9c6871a971c61ecfbc08e # v6.3.2`, role from `secrets.AWS_SDK_READER_ROLE_ARN`, `us-east-2`, `role-duration-seconds: 900`, `role-session-name: github-${{ github.run_id }}`, `mask-aws-account-id: true` |
| Download SDK | `uv run scripts/download_sdk.py` |
| Install | `uv sync --locked` |
| Check SDK | `uv run python -c "import corporate_ai_sdk; print(corporate_ai_sdk.hello())"` |

- `scripts/download_sdk.py`: a version matching `\.dev\d+$` downloads from `corporate-ai-sdk-dev`, any other from `corporate-ai-sdk-release`; every other behavior and message unchanged
- Terraform commands, as in the SDK's `AGENTS.md`: format `terraform fmt -check -recursive -diff infrastructure/terraform`, offline init `terraform -chdir=infrastructure/terraform init -backend=false -input=false -lockfile=readonly`, validate, lock refresh, and, signed in, init against the store with `-backend-config="bucket=corporate-ai-platform-tfstate-$(aws sts get-caller-identity --query Account --output text)"`, plan, and apply

## Rollout and rollback

Apply the role, store the secret, then push `ci.yml` straight to `main`, which has no ruleset until spec 00006. To roll back: delete `ci.yml`, `gh secret delete AWS_SDK_READER_ROLE_ARN`, and `terraform destroy`, which removes only the role and its policy.

## Security

- No access keys: OIDC tokens only, for 15-minute sessions. Fork pull requests get no OIDC token or secret, so they cannot sign in
- The role can only download SDK assets from the release repository: no dev repository, no token, no publish, list, delete, status, or policy action
- The secret only makes GitHub mask the account ID; `mask-aws-account-id` masks it in every later log line, including the AWS CLI's denial for a dev pin. The output stays `sensitive` and is piped, never printed
- The session's credentials stay in the job's environment after the download, read-only and expiring in 15 minutes
- Terraform runs only from the Mac with `aws login`; the platform keeps owning the OIDC provider and the bucket

## Business rules

- Releases only in the pipeline; dev pins only on a developer's machine, never committed: the pipeline's refusal is what keeps them out of `main`
- To try a dev version: set its file name in `[tool.uv.sources]`, download, `uv lock && uv sync`; return with `git restore pyproject.toml uv.lock && uv sync`
- A dev version deleted from the registry makes its download fail with `ResourceNotFoundException`
- `ci.yml` keeps `pull_request` (never `pull_request_target`), `contents: read`, and every action pinned to a full SHA

## Acceptance checks

Before any `gh` write, `gh api user --jq .login` prints `Mangamicker`. ARNs and plan output go through `sed -E 's/[0-9]{12}/<account-id>/g'`.

- Format, offline init, and validate pass without a session. Signed in, the plan creates 2 resources; after the apply, a second plan prints `No changes.`
- `aws iam simulate-principal-policy` on the role: `allowed` for `GetPackageVersionAsset` on the release package; `implicitDeny` for it on the dev package, and for `ReadFromRepository`, `PublishPackageVersion`, `ListPackageVersions`, `DeletePackageVersions`, `GetAuthorizationToken`, and `s3:ListAllMyBuckets`. The trust policy holds exactly the two subjects
- Script tests: a dev pin builds the command with `corporate-ai-sdk-dev`, a release pin with `corporate-ai-sdk-release`. Signed in, pinning `0.2.1.dev44` in a temporary copy downloads it; `uv lock`, `hello()` prints `0.2.1.dev44`, and `26 passed`
- The push run on `main` and a throwaway pull request run print `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl` and `Hello from corporate-ai-sdk 0.2.0`
- A second throwaway pull request with the `0.2.1.dev44` pin fails at Download SDK with `AccessDeniedException`, the account ID shown as `***`; both are closed with `gh pr close --delete-branch`
- No account ID in any committed file or in the runs' logs (`gh run view --log`, searched); Ruff, Pyright, and Pytest pass; every documented command runs as written

## Files

- `infrastructure/terraform/`: `versions.tf`, `providers.tf`, `variables.tf`, `backend.tf`, `github_oidc.tf`, `outputs.tf`, `.terraform.lock.hcl`
- `.github/workflows/ci.yml`; `.gitignore`: `.terraform/`, `*.tfstate`, `*.tfstate.*`, `*.tfvars`, `*.tfvars.json`, `*.tfplan`
- `scripts/download_sdk.py`, `tests/unit/test_download_sdk.py`
- `AGENTS.md`: folders; Terraform and sign-in commands; the role, the secret, and the pipeline; trying a dev version; the rules above; this spec in the tree. `README.md`: trying a dev version and a short pipeline note
- `.cursor/specs/00004-banking-api-container/spec.md`: its commit `b5b0117`. Workspace: `PROGRESS.md`

## Approach

1. Spec 00004 is `AUDITED`, committed as `b5b0117`, and pushed.
2. Change the script and its tests; try the dev pin in a temporary copy.
3. Write the Terraform module, lock providers, run the offline checks, plan, apply, simulate, and store the secret.
4. Write `ci.yml` and the docs, and leave the changes for review. After your audit, commit with `create-commit`, push to `main`, read the push run, then run the two throwaway pull requests and record the results.

## Results

Recorded on 2026-12-28, on the Mac, with Terraform `1.17.3`, signed in with `aws-tech-learn`, and on GitHub Actions after the audit.

- Script: `download_sdk.repository()` returns `corporate-ai-sdk-dev` for `0.2.1.dev44` and `1.0.0.dev0`, `corporate-ai-sdk-release` for `0.2.0` and `1.10.3`; a dev pin builds the command with the dev repository, version, and asset
- In a temporary copy pinned to `0.2.1.dev44`: `Downloaded wheels/corporate_ai_sdk-0.2.1.dev44-py3-none-any.whl`, `uv lock` printed `Updated corporate-ai-sdk v0.2.0 -> v0.2.1.dev44`, `hello()` printed `Hello from corporate-ai-sdk 0.2.1.dev44`, `26 passed`. Pinned to the missing `0.2.1.dev99`: `ResourceNotFoundException`, `Package version not found in repo`, exit `254`
- Terraform: providers locked at AWS `6.75.0` for `darwin_arm64` and `linux_amd64`; format, offline init, and validate passed. The plan showed `Plan: 2 to add, 0 to change, 0 to destroy.`, the trust's `aud` `sts.amazonaws.com` and the two subjects, and one statement `DownloadSdkReleases`. Apply: `Resources: 2 added`; a second plan: `No changes.`, exit `0`
- `simulate-principal-policy` with `aws:RequestedRegion=us-east-2`: `allowed` for `GetPackageVersionAsset` on the release package; `implicitDeny` for it on the dev package, and for `ReadFromRepository` on the release repository, `PublishPackageVersion`, `ListPackageVersions`, `DeletePackageVersions`, `GetAuthorizationToken` on the domain, and `s3:ListAllMyBuckets`. `get-role` showed exactly the two subjects
- `gh api user` printed `Mangamicker`; `gh secret list` shows `AWS_SDK_READER_ROLE_ARN`, set from the piped output
- `ci.yml`: three actions, each pinned to a 40-character SHA
- Ruff lint `All checks passed!`, Ruff format `17 files already formatted`, Pyright strict `0 errors`, Pytest `26 passed`. The account ID appears in `0` files Git tracks or would add
- Audited on 2026-12-28; committed as `cfcf48a` and pushed to `main`; `git ls-remote origin main` matched `HEAD`
- Push run #1 on `main` (`52443965534`): every step passed; `Downloaded wheels/corporate_ai_sdk-0.2.0-py3-none-any.whl`, `Hello from corporate-ai-sdk 0.2.0`. `GetPackageVersionAsset` alone is enough to download
- [Pull request #1](https://github.com/Mangamicker/banking-api/pull/1), README only: run #2 (`52444115074`, `pull_request`) passed with the same two lines
- [Pull request #2](https://github.com/Mangamicker/banking-api/pull/2), pinned to `0.2.1.dev44` with its `uv.lock`: run #3 (`52444150494`, `pull_request`) failed at Download SDK with `AccessDeniedException`, `User: *** is not authorized to perform: codeartifact:GetPackageVersionAsset on resource: arn:aws:codeartifact:us-east-2:***:package/corporate-ai/corporate-ai-sdk-dev/...`; Install and Check SDK skipped
- Pushing the two throwaway branches started no push run. Both pull requests were closed with `gh pr close --delete-branch`; only `main` remains. The account ID matched `0` times in each of the three runs' logs
