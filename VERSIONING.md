# Versioning spec

Pipelines in the PMBB nf-toolkit use semantic versioning from the user's point of view: **MAJOR.MINOR.PATCH** answers the question "will my existing params file, inputs and downstream steps still work and give comparable results?" Contributors and the AI reviewer apply the same rules.

## What counts as a major release

| Bump | Qualifies when | Detectable automatically? |
|---|---|---|
| **MAJOR** | A parameter is removed or renamed, or changes type. A new **required** parameter is added. A default changes in a way that changes results. An output file or column is renamed or removed, or the `manifest.json` / I/O standard version changes incompatibly. Minimum Nextflow version rises (e.g. the 26.04.6 migration). The statistical method changes (e.g. a tool major-version upgrade that alters results). | Partly: schema diff (removed, renamed, type, required) and manifest/I/O spec diff are mechanical. Method and default-semantics changes need judgement. |
| **MINOR** | New optional parameter, new output, new supported input format, new profile. Backward compatible. | Yes: schema diff (added optional params) |
| **PATCH** | Bug fix with no interface change, docs, container rebuild with same tool versions | Yes: no schema/manifest diff |

## Conventional commits

PR titles are Conventional Commits, checked in CI. Squash merges make the PR title the commit message on `main`.

- `fix:` PATCH bump.
- `feat:` MINOR bump.
- `feat!:` / `fix!:` (or a `BREAKING CHANGE:` footer) MAJOR bump. During 0.x, release-please is configured with `bump-minor-pre-major`, so a breaking change bumps the minor version.

The `schema-diff` action compares the PR's `nextflow_schema.json` with the last release tag and labels the PR `breaking` or `feature`. A breaking diff with a title that has no `!` fails CI. Default or method changes the diff can't see are a judgement call: review them locally (`/code-review` in Claude Code, or by hand), and mark them with `!` when results change.

## How releases happen

release-please reads the commits on `main` and opens a release PR with the next version and CHANGELOG. It bumps `manifest.version` and `process.container` in `nextflow.config` through the `// x-release-please-version` annotations, so never edit versions by hand. Merging the release PR tags the release, which triggers the container build (and the DOI, for qualifying majors).

### First release: `Release-As: 1.0.0`

A pipeline starts at 0.x and goes public at v1.0.0. To make release-please propose exactly 1.0.0, add a `Release-As: 1.0.0` footer to a commit on `main`, for example an empty commit:

```
chore: release 1.0.0

Release-As: 1.0.0
```

Then merge the release PR it opens.

Note: with the org's release GitHub App (secrets `RELEASE_APP_ID` and `RELEASE_APP_PRIVATE_KEY`, app installed on the repo), release-please opens its PRs as the app, so CI runs on them and they merge through the ruleset like any PR. Without the app it falls back to `github.token`: GitHub starts no workflows for PRs opened that way, so the required checks never report and the ruleset blocks the merge. Close and reopen the PR to start CI. Org secrets don't reach private repos on GitHub Free, so private `-next` repos use the fallback; they have no ruleset, so their release PRs merge as before. The release workflow's `ci-green` gate still checks CI on the merge SHA before anything is released. If the secrets are set but the app is not installed on the repo, the release job warns and falls back to `github.token`: release PRs then need a close and reopen to get CI, as before. Install the app on the repo (Appendix S3b) to fix it.

## Zenodo DOI rule

A DOI is created only for a **major** release (X.0.0 with X >= 1) of a **public** repo. The release workflow's `zenodo` job checks the release is `major != 0`, `minor == 0`, `patch == 0` and that the repo is not private. Minor, patch and 0.x releases never get a DOI.

## Docker `:latest` rule

Every release pushes `pennbiobank/<x>:<version>`. The `:latest` tag is pushed **from 1.0.0 on** only; 0.x releases never move `:latest`.
