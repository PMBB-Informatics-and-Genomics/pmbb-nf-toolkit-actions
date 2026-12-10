# pmbb-nf-toolkit-actions

Shared GitHub Actions for the PMBB Nextflow pipelines (`pmbb-nf-toolkit-<x>`). Pipeline repos keep thin caller workflows and call the reusable workflows here, pinned to a major-version tag such as `@v1`.

## What is in this repo

Reusable workflows (`.github/workflows/`):

| Workflow | Name | Inputs | Secrets |
|---|---|---|---|
| `ci.yml` | `pipeline-ci` | `image` (required), `actions-ref` (default `v1`), `nextflow-version` (default `24.04.3`), `nf-test-version` (default `0.9.2`), `extended` (default false), `pytest` (default false), `working-directory` (default `.`) | none |
| `release.yml` | `pipeline-release` | `image` (required), `actions-ref` (default `v1`), `zenodo-sandbox` (default false), `required-checks` (default `ci / Checks,ci / Stub run,ci / nf-test`) | `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` (required); `ZENODO_TOKEN`, `RELEASE_APP_ID` + `RELEASE_APP_PRIVATE_KEY` (optional; org secrets of the release GitHub App, so release PRs get CI) |
| `ai-review.yml` | `ai-review` | `pr-number` (optional) | `ANTHROPIC_API_KEY` (optional) |
| `selftest.yml` | `selftest` | none | none |

`ci.yml` has jobs `Checks` (conventional PR title, scrub, version and container tag in sync, README tables, schema diff), `Stub run`, `nf-test` (builds the image from `docker/`, runs `core`-tagged tests, or all tests when `extended` is true) and an optional `pytest`. `release.yml` waits for the required CI checks on the commit, runs release-please, pushes the image, and creates the Zenodo DOI for qualifying releases. `selftest.yml` tests this repo itself against `tests/fixture-pipeline/`.

Composite actions (`actions/`):

- `scrub`: fails if PMBB/LPC site-specific strings are in tracked files. Also available as the `pmbb-scrub` pre-commit hook (`.pre-commit-hooks.yaml`).
- `schema-diff`: compares `nextflow_schema.json` with the last release tag and labels the PR `breaking` / `feature`.
- `readme-tables`: regenerates (or checks) the README parameter tables from `nextflow_schema.json`.
- `zenodo`: `zenodo_release.py`, used by the release workflow.

Other files:

- `templates/pipeline/`: the scaffold for a new pipeline repo (callers, `CLAUDE.md`, `conf/base.config`, release-please config, Dockerfile, metadata).
- `templates/ruleset-main.json`: the `main` branch ruleset (no deletion, no force push, PR required, required checks).
- `scripts/new-pipeline-repo.sh`: creates and configures a pipeline repo (`new-pipeline-repo.sh <short-name> [--next] [--scaffold <dir>]`).

See [CONVENTIONS.md](CONVENTIONS.md) for the pipeline repo standard and the migration checklist, and [VERSIONING.md](VERSIONING.md) for what counts as a major, minor or patch release.

## How pipelines call `@v1`

Each pipeline has three small caller workflows, copied from `templates/pipeline/.github/workflows/`:

```yaml
# .github/workflows/ci.yml
permissions: {contents: read, pull-requests: write}
jobs:
  ci:
    uses: PMBB-Informatics-and-Genomics/pmbb-nf-toolkit-actions/.github/workflows/ci.yml@v1
    with: {image: pennbiobank/<x>}
    secrets: inherit
```

```yaml
# .github/workflows/release.yml
permissions: {contents: write, pull-requests: write, checks: read, issues: write}
jobs:
  release:
    uses: PMBB-Informatics-and-Genomics/pmbb-nf-toolkit-actions/.github/workflows/release.yml@v1
    with: {image: pennbiobank/<x>}
    secrets: inherit
```

```yaml
# .github/workflows/ai-review.yml
permissions: {contents: read, pull-requests: write, id-token: write}
jobs:
  ai-review:
    uses: PMBB-Informatics-and-Genomics/pmbb-nf-toolkit-actions/.github/workflows/ai-review.yml@v1
    secrets: inherit
```

Requirements for callers:

- **Declare `permissions:` explicitly.** New repos get a read-only default workflow token (set by `new-pipeline-repo.sh`), so each caller grants what it needs:
  - CI caller: `contents: read`, `pull-requests: write`.
  - Release caller: `contents: write`, `pull-requests: write`, `checks: read`, `issues: write`.
  - AI-review caller: `contents: read`, `pull-requests: write`, `id-token: write`.
- **The CI schema-diff step needs `pull-requests: write`** on the caller job, because it adds the `breaking` / `feature` labels to the PR. `ci.yml` itself checks out with `fetch-depth: 0` (so it can find the last release tag) and passes `GH_TOKEN` to the step.
- **The CI caller job id must be `ci`.** The release workflow's `ci-green` gate waits for the checks named `ci / Checks`, `ci / Stub run` and `ci / nf-test` (its `required-checks` input), and `templates/ruleset-main.json` requires the same names. A different job id changes the check names and breaks both.
- **The AI review is a no-op unless `ANTHROPIC_API_KEY` is set.** It posts a notice and skips. Never make it a required check. Run `/code-review` locally instead.
- **Moving the `v1` tag ships non-breaking workflow updates** to every pipeline that pins `@v1`. Breaking workflow changes get a new major tag, `v2`, and pipelines move to it deliberately.

The `actions-ref` input (default `v1`) chooses which ref of this repo the workflows check out for the composite actions and scripts. Leave it at the default unless you are testing a change.
