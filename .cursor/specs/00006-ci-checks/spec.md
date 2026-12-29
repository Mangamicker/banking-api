# CI checks

Status: AUDITED

## Outcome

The `checks` job from spec 00005 also runs Ruff lint, Ruff format check, Pyright, Pytest, and the Terraform format, init, and validate checks, each its own step, on every pull request into `main` and every push to `main`. A repository ruleset on `main` lets a change in only through a squash-merged pull request whose `checks` job passed on a branch up to date with `main`. Nobody can push to `main` directly, force push to it, or delete it, the owner included.

## Out of scope

- Building, testing, and publishing the container image, the deployment, and its smoke test: 01B.07
- Checking the SDK against the platform's versioned API schema: 01B.08
- Python versions other than 3.12, required reviews, CODEOWNERS, signed commits
- Any change to `src/`, `tests/`, `scripts/`, `infrastructure/`, or the local commands

## Reference

- User story: `AI-00034` (`user-stories/AI-00034-broken-banking-api-changes-cannot-merge-into-main.md`), roadmap increment 01B.06
- `BANKING_AI_PLATFORM_SPEC_v2.md` section 23, "Independent CI/CD and contracts": each repository has its own pull request gates
- To mirror: `corporate-ai-sdk:.cursor/specs/00002-ci-checks/spec.md` (ruleset and throwaway pull requests) and the SDK workflow's check and Terraform steps with their SHAs
- [Repository rulesets REST API](https://docs.github.com/en/rest/repos/rules)

## Contract

- `.github/workflows/ci.yml` from spec 00005, triggers and permissions unchanged. Job `checks`, after Check SDK:

| Step | Uses or runs |
| --- | --- |
| Lint, Format, Type check, Test | `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run pytest` |
| Set up Terraform | `hashicorp/setup-terraform@dfe3c3f87815947d99a8997f908cb6525fc44e9e # v4.0.1`, `terraform_version: "1.17.3"`, `terraform_wrapper: false` |
| Terraform format, init, validate | `terraform fmt -check -recursive -diff infrastructure/terraform`, `terraform -chdir=infrastructure/terraform init -backend=false -input=false -lockfile=readonly`, `terraform -chdir=infrastructure/terraform validate` |

- Ruleset `main`, the record to recreate it: `target: branch`, `enforcement: active`, `conditions.ref_name.include: ["~DEFAULT_BRANCH"]`, `bypass_actors: []`, and:

| Rule | Parameters |
| --- | --- |
| `pull_request` | `required_approving_review_count: 0`, `allowed_merge_methods: ["squash"]`, every other review option `false`, including `require_extra_approval_for_unattributed_changes` |
| `required_status_checks` | context `checks` from GitHub Actions (`integration_id: 15368`), `strict_required_status_checks_policy: true` |
| `non_fast_forward` | none |
| `deletion` | none |

- Results: each pull request's Checks tab and merge box, the commit status on `main`, the Actions tab, and a `ci.yml` badge at the top of `README.md`
- The flow for every change, in `AGENTS.md`: `git switch -c <branch>`, commit with `create-commit`, `git push -u origin <branch>`, open the pull request with `create-pull-request`, `gh pr checks --watch`, `gh pr merge --squash --delete-branch`, `git switch main && git pull --ff-only`

## Rollout and rollback

The commit with these steps is the last direct push to `main`. The ruleset is created once its push run passes, and every later change, this spec's results included, goes through a pull request. To roll back the rule, set `enforcement` to `disabled` or delete it with `gh api`; the steps then go through a pull request. If GitHub Actions is down, nothing merges; disabling the rule is the visible escape hatch.

## Security

- The workflow's permissions, triggers, and role are unchanged from spec 00005; the checks use no other secret and no running platform
- The required check is tied to the GitHub Actions app, so a status from another app or token cannot satisfy it
- No bypass actors, so the owner cannot skip the rule

## Business rules

- Steps run exactly the commands in `AGENTS.md`; when one changes there, `ci.yml` changes in the same commit. `uv` stays `0.13.1` and Terraform `1.17.3`
- The first failing step fails the job; later steps show as skipped
- Never add path filters or rename `checks`: a required check that does not run blocks a pull request forever
- `strict`: a pull request behind `main` is updated (`gh pr update-branch`) and passes again before it merges
- Unlike the SDK, no version is raised per pull request: the banking API publishes no package

## Acceptance checks

Before any `gh` write, `gh api user --jq .login` prints `Mangamicker`. Throwaway pull requests are titled "CI check, do not merge", are not drafts, and are closed with `gh pr close --delete-branch`; a merge is attempted only once the merge state is `BLOCKED`.

- Every `uses:` is pinned to a 40-character SHA; the local checks exit `0`
- The direct push of this change runs `checks` with every step green, from app ID `15368`; the badge shows passing
- `gh api repos/Mangamicker/banking-api/rulesets/<id>` matches the Contract; a direct push of an empty commit to `main` is rejected with `GH013`, and `origin/main` is unchanged
- Throwaway branch `ci-check-00006`, one commit at a time, each reverting the one before:

| Commit | Expected |
| --- | --- |
| 1, README only | Every step passes, merge state `CLEAN` |
| 2, the health test expects `{"status":"up"}` | Fails at `Test`, the log names `test_health_reports_ok`; merge refused |
| 3, an unused import in `src/api/health.py` | Fails at `Lint` (`F401`), later steps skipped; merge refused |
| 4, a badly formatted line in `src/api/health.py` | Fails at `Format`; merge refused |
| 5, `get_health()` returning `"ok"` | Fails at `Type check`; merge refused |
| 6, a badly indented `infrastructure/terraform/variables.tf` | Fails at `Terraform format`; merge refused |

- This spec's results reach `main` through a pull request merged with `gh pr merge --squash` after `checks` passes

## Files

- `.github/workflows/ci.yml`: the steps above
- `AGENTS.md`: the CI section with triggers, steps, and where results show; a "Changing main" section with the rule and the flow; the rules above; this spec in the tree
- `README.md`: the CI badge and a "Continuous integration" section saying changes reach `main` only through a pull request whose checks passed
- `.cursor/specs/00005-pipeline-sdk-reader-role/spec.md`: its commit and push. Workspace: `PROGRESS.md`

## Approach

1. Spec 00005 is `AUDITED`, pushed, and its push run passed.
2. Add the steps and the docs, run the local checks, and leave the changes for review.
3. After your audit, commit with `create-commit` and push to `main`, the last direct push; read the push run and its check run's app ID.
4. Create the ruleset with `gh api -X POST repos/Mangamicker/banking-api/rulesets`, read it back, and try the direct push.
5. Push the throwaway commits in turn, read each run, and close the pull request.
6. Record the results here and merge them through a pull request.

## Results

Recorded on 2026-12-28, on the Mac and on GitHub Actions; the ruleset and the throwaway pull request after the audit.

- `ci.yml` steps, parsed: `Checkout`, `Set up uv`, `Sign in to AWS`, `Download SDK`, `Install`, `Check SDK`, `Lint`, `Format`, `Type check`, `Test`, `Set up Terraform`, `Terraform format`, `Terraform init`, `Terraform validate`; triggers unchanged; `4` of `4` `uses:` pinned to a 40-character SHA with its version
- Ruff lint `All checks passed!`, Ruff format `17 files already formatted`, Pyright strict `0 errors`, Pytest `26 passed`; Terraform format passed, and offline init and validate passed in a copy without `.terraform/`, as on a runner
- Audited on 2026-12-28; committed as `3f1d0dc`, the last direct push to `main`; `git ls-remote origin main` matched `HEAD`
- Push run #4 (`52446095601`): all 14 steps passed; the `checks` check run came from app ID `15368` (`github-actions`); the badge shows passing
- Ruleset `main`, ID `30764301`, read back with `gh api repos/Mangamicker/banking-api/rulesets/30764301`: matches the Contract, `bypass_actors` empty. Created without `require_extra_approval_for_unattributed_changes`, GitHub set it to `true`; updated with `PUT` to `false`
- A direct push of an empty commit to `main` was rejected with `GH013`, "Changes must be made through a pull request." and "Required status check "checks" is expected."; `origin/main` stayed at `3f1d0dc`
- [Pull request #3](https://github.com/Mangamicker/banking-api/pull/3), branch `ci-check-00006`, after `gh api user` printed `Mangamicker`:

| Commit | Run | Result |
| --- | --- | --- |
| 1, README only | #5 `52446323205` | Every step passed, merge state `CLEAN` |
| 2, the health test expects `{"status":"up"}` | #6 `52446457139` | Failed at `Test`, `FAILED tests/unit/test_health.py::test_health_reports_ok`; `BLOCKED`, and `gh pr merge --squash` refused: "the base branch policy prohibits the merge" |
| 3, `import os` in `src/api/health.py` | #7 `52446613606` | Failed at `Lint`, `F401`, every later step skipped; `BLOCKED` |
| 4, `APIRouter(tags=['health'])` | #8 `52446731166` | Failed at `Format`; `BLOCKED` |
| 5, `get_health()` returning `"ok"` | #9 `52446835507` | Failed at `Type check`; `BLOCKED` |
| 6, `type = string` indented in `variables.tf` | #10 `52446943304` | Failed at `Terraform format`, init and validate skipped; `BLOCKED` |

- Each failure was first reproduced locally, with every earlier check passing. The merge was attempted only on commit 2; the others show the refusal through the `BLOCKED` merge state. Closed with `gh pr close --delete-branch`; only `main` remains. The account ID matched `0` times in each of runs #4 to #10's logs
- These results reached `main` through a pull request merged with `gh pr merge --squash` after `checks` passed
