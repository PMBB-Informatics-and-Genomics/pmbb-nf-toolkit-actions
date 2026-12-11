# Pipeline conventions

The rules every `pmbb-nf-toolkit-<x>` pipeline repo follows. They are borrowed from nf-core and match the layout of the template in `templates/pipeline/`. Versioning rules are in [VERSIONING.md](VERSIONING.md).

## Repo layout

```
pmbb-nf-toolkit-<x>/
  main.nf                     # entry workflow
  nextflow.config             # params defaults, manifest (name, version, nextflowVersion), generic profiles
  nextflow_schema.json        # single source of truth for params (nf-schema validation)
  conf/                       # base.config (resources by label), test.config, generic docker/singularity/slurm/lsf profiles
  modules/<name>/main.nf      # one process per module, stub: blocks
  subworkflows/               # if needed
  bin/                        # scripts
  tests/                      # nf-test suites + small synthetic data (or fetch script)
  docker/Dockerfile           # image = pennbiobank/<x>:<version> + :latest
  docs/                       # optional extra docs
  README.md                   # generated tables + prose
  CHANGELOG.md
  CITATION.cff / .zenodo.json
  CLAUDE.md                   # module contract, test commands, forbidden actions
  .github/workflows/          # thin callers of the shared reusable workflows
```

## Rules

- No absolute paths. No queue names, hostnames or PMBB identifiers. The `scrub` action and pre-commit hook enforce this.
- Profiles are **generic**. Site specifics come from `-c` / `-profile` in the private pmbb-nf-toolkit-site repo.
- Every process has a resource label and a `stub:` block.
- `manifest.nextflowVersion` pins the supported Nextflow version.
- Outputs follow the I/O standards and write a `manifest.json`.

## The CLAUDE.md contract

Each pipeline repo carries a `CLAUDE.md` (the starting point is `templates/pipeline/CLAUDE.md`; add pipeline-specific notes). Its contract section says:

- Every process: one resource label and a `stub:` block.
- Every param is in `nextflow_schema.json` with a type and a description. The output directory param is `outdir`.
- No absolute paths, queue names, hostnames or PMBB identifiers.
- The Docker build context is `docker/` only. Never COPY pipeline code into the image.
- `manifest.version` and `process.container` carry `// x-release-please-version`. Never edit versions by hand.
- PR titles are Conventional Commits; use `!` for anything VERSIONING.md calls MAJOR. Update README prose in the same PR as behaviour or param changes.

## Resource labels and `outdir`

Use exactly one of the nf-core style labels on each process: `process_single`, `process_low`, `process_medium`, `process_high`, `process_long`, `process_high_memory`. Their resources are defined in `conf/base.config` (from the template), which `nextflow.config` includes.

The output directory param is always named `outdir`.

## Params file vs site config

A run takes two kinds of input, kept in separate files:

- **Params file** (`-params-file params.yaml`, YAML or JSON): the run's choices only: inputs, phenotypes, cohorts, covariates, `outdir`. Every name is in `nextflow_schema.json`, which validates it.
- **Site config** (`-c` / `-profile`, from the private pmbb-nf-toolkit-site repo): executor, queues, container engine, resource overrides, reference paths.

The legacy workbench put all of this in one `conf/*.config`. The overhaul split it because:

1. **Pipeline repos are public and scrubbed.** They can't hold paths, queues or hostnames, so site material has to live somewhere else.
2. **The params file is the versioned interface.** Schema validation, the `schema-diff` check and [VERSIONING.md](VERSIONING.md) ("will my existing params file still work?") all key on it. The same file runs on any site; only the `-c` config changes.
3. **Precedence protects run settings.** The command line beats `-params-file`, which beats `params { }` in a `-c` config, which beats pipeline defaults. A site config can't silently override a run's choices.
4. **Site CI uses the same format.** Site test cases are `tests/<x>/<case>/params.yaml` ([M9](#migration-checklist)).

Params set inside `params { }` in a `-c` config still work (the names are the same), but they aren't the recommended pattern. Use `-c`, never `-C`, which drops the pipeline's own config (profiles, defaults, resource labels). The user-facing version of this section is "Configuring a run" in a pipeline README (see the saige-family README).

## Test tiers

- **`core`**: nf-test cases tagged `core` run on every PR (`nf-test test --tag core`).
- **Extended**: everything else (untagged cases) is the extended tier. It runs when the CI caller passes `extended: true`: by manual dispatch, the `extended-tests` PR label, or an optional weekly schedule.
- The `ci` workflow also runs a stub run (`nextflow run . -profile test -stub-run --outdir stub-results`) and the repo-level checks (PR title, scrub, version sync, README tables, schema diff).
- **Versions:** nf-test 0.9.2 works with Nextflow 24.04.3 (checked in the phenotyping pilot, 2026-12-03); these are the `ci.yml` defaults.
- **Runner size:** GitHub-hosted runners for private repos have 2 CPUs and 7 GB. The `test` profile must cap every label, e.g. `process.resourceLimits = [cpus: 2, memory: '6.GB', time: '1.h']`, or tasks labelled `process_medium` and up fail with "Process requirement exceeds available CPUs".

## Lessons from the pilots

- **Files a script opens by path must be process inputs.** If a script reads a path from a config (a table named in a YAML, say), declare that file as a process input too. Docker mounts only the work directory and declared inputs, so a pipeline that works without a container fails under `-profile docker`.
- **Keep snapshot outputs deterministic.** Sort channels before `collect` when the order reaches an output file (for example `toSortedList { a, b -> a.name <=> b.name }`), or snapshots and users see a different column order on every run.
- **First release is 0.1.0.** The template sets `"initial-version": "0.1.0"` in `release-please-config.json`. Without it, release-please proposes 1.0.0 for a repo whose manifest is `0.0.0` and has no release yet (phenotyping pilot, 2026-12-03).
- **Check what the image really contains.** A `pip:` section in `environment.yml` can silently replace a conda-pinned package (pip installs its own copy). After a build, run `pip list` and `pip check` in the image and pin what actually resolved, in both `docker/environment.yml` and `requirements.txt`.
- **Set analysis-dependent param defaults before the `include` lines.** An included module gets a copy of `params` as it is at include time. A default set later in `main.nf` (`params.x = ...` after the includes) is null inside modules. Keep such defaults out of `nextflow.config` too: params set there are read-only, so `main.nf` can't override them (SAIGE pilot, 2026-12-03).
- **Open input paths with Nextflow `file()`, never `java.io.File`.** Tests read test-data release assets by https URL; `file()` handles URLs and process inputs stage them, `java.io.File` fails (SAIGE pilot).
- **Make the image smoke test import everything.** `docker/smoke.sh` should import every Python package the scripts use and run each tool's `--help`. An unpinned upstream (NEAT-Plots) changed its layout and only a strict import caught it (SAIGE pilot).
- **Run the smoke test without activation.** The phenotyping v0.1.0 smoke test ran under `micromamba run`, so it passed while the image had no `/opt/conda/bin` on `PATH`; the first LPC task failed with "Command 'ps' required by nextflow ... cannot be found" (2026-12-08). See the Image rule.
- **Expect a dev test to pass by accident.** Dev test folders can hold stray files that hide a wrong path (SAIGE variant PheWAS read `<prefix>.fam`, which existed only as a copy). Tests that read clean release assets catch this; fix the pipeline, not the data.

## Test data rule (every pipeline ships public test data)

Every pipeline must have a small, publicly available test dataset that runs its main path end to end on a GitHub-hosted runner. **There is no stub-only exemption.** A pipeline that can't be tested in CI can't be released.

Reference-heavy pipelines (LD panels, annotation caches, reference panels) are the hard cases. Options, cheapest first:

1. **Subset public references** to one chromosome or region (e.g. chr22 from 1000G) and commit or fetch them. Works when the tool tolerates partial references.
2. **Build toy references** from public data, e.g. a small LD panel computed from 1000G chr22 samples, or an annotation cache cut down to one region. The results don't need to be scientifically meaningful, only deterministic enough to check.
3. **Fetch and cache** larger public references for the CI extended tier (`actions/cache`, or release assets of `pmbb-nf-toolkit-test-data`). These must fit runner limits: about 14 GB free disk on standard runners, more on larger runners, and a 6 h job limit.

CI core still needs option 1 or 2. Option 3 only adds coverage.

**Where test data lives:** a dataset used by **one pipeline only** and **50 MB or less in total** is committed to that pipeline repo under `tests/data/`. That keeps every file below GitHub's 50 MB per-file warning; GitHub blocks files over 100 MB. A dataset used by **two or more pipeline repos** goes in `pmbb-nf-toolkit-test-data`, whatever its size, so there is one copy and pipelines can chain on the same data. Modules inside one repo count as one pipeline.

**Reuse before you build (every time test data is created or changed):**

1. Search `pmbb-nf-toolkit-test-data/inventory/datasets.csv` and `usage.csv` for a dataset that already covers the need (same data type, build and chr22 window). Use it if it exists, and add a `usage.csv` row for the new pipeline.
2. Check the other pipeline repos' `tests/data/` for something equivalent. If a second pipeline needs a dataset that lives in one pipeline repo, **move it** to `-test-data` as a release asset and point both pipelines at it. Don't copy it.
3. Only build a new dataset when nothing fits. Add it to the inventory first (`inventory/src/`, then `build.py`), and slice it to the shared chr22 window so it chains with the core fixtures. A larger one, or one shared by several pipelines, is built in `pmbb-nf-toolkit-test-data` and published there as a release asset tagged `<dataset-id>-v<N>`. Pipeline CI downloads it, checks its checksums and caches it.

**Deliverable:** each pipeline's migration includes a feasibility entry (in `tests/README.md`) listing the test dataset and its source and licence, its size, the CI runtime, and which option was used. If no option works for a pipeline, that blocks its v1.0.0 and gets escalated. Real-data runs on a cluster don't fill the gap.

## Docker context rule

The image build context is the repo's `docker/` directory only (the CI and release workflows build with `context: docker`). `FROM` is pinned to a version tag. Never COPY pipeline code into the image; Nextflow provides the code at run time. The image is `pennbiobank/<x>:<version>`, plus `:latest` from 1.0.0 on.

## Image rule (works under Singularity, checked after every build)

The LPC and most HPCs run the image with Singularity/Apptainer, which differs from Docker in two ways that have broken a release (phenotyping v0.1.0 on the LPC): it skips the Docker `ENTRYPOINT`, so micromamba/conda activation never happens, and it runs as the calling, non-root user.

- **Tools are on the image's own `PATH`.** Set `ENV PATH=/opt/conda/bin:$PATH` (or wherever the tools live). Never rely on the entrypoint or `micromamba run` to find them.
- **`bash` and `ps` are in the image.** Nextflow needs both in every task (`ps` for task metrics; conda `procps-ng` or apt `procps`).
- **`docker/smoke.sh` lists everything the pipeline uses:** each tool's `--version`/`--help` and one import of every Python (or R `library()`) package the scripts need. The Dockerfile copies it to `/usr/local/bin/nftk-smoke` and runs it last, in exec form (`RUN ["/bin/sh", "/usr/local/bin/nftk-smoke"]`), so the build's activating `SHELL` can't hide a `PATH` problem.
- **CI checks it the Singularity way.** After building the image, the shared CI runs it with `--entrypoint ""` as uid 54321 with `HOME=/tmp`: `ps` must be on `PATH` and `nftk-smoke` must pass. A missing `nftk-smoke` is a warning for now and becomes an error once every pipeline has one.

## Adding a pipeline

1. Create and configure the repo with `scripts/new-pipeline-repo.sh`:

   ```
   new-pipeline-repo.sh <short-name> [--next] [--scaffold <dir>]
   ```

   It creates a private repo `pmbb-nf-toolkit-<short-name>` (with `-next` appended when `--next` is given, for a pipeline that will later swap with an existing public repo), applies squash-only merge settings, a read-only default workflow token, the labels `breaking`, `feature`, `needs-judgement`, `extended-tests` and `lpc-failure`, and sets the Docker Hub secrets (plus `ANTHROPIC_API_KEY` if a key file is present). With `--scaffold <dir>` it clones the repo and copies `templates/pipeline/` into it, filling in the name and repo placeholders. It needs an authenticated `gh` and the Docker Hub token file it names.
2. Once the pipeline repo is public (at the v1.0.0 swap), apply `templates/ruleset-main.json` as the `main` ruleset, run from this repo's checkout: `gh api -X POST repos/PMBB-Informatics-and-Genomics/<repo>/rulesets --input templates/ruleset-main.json`.
3. Follow the migration checklist below.

## Migration checklist


- [ ] **M1 Create (🐙 Zach):**
  - Swapping pipeline: `scripts/new-pipeline-repo.sh <x> --next --scaffold <local checkout dir>`.
  - Brand-new or private-forever pipeline: the same without `--next`.
  - Then add the repo to the `nftk-lpc` and `nftk-site-ci` PATs.
- [ ] **M2 Copy code, no history (🖥 Claude):**
  - Nextflow → `main.nf` + `modules/<process_name_lowercase>/main.nf`, one process per module.
  - Helper scripts → `bin/` (`chmod +x`).
  - Dockerfile + env files → `docker/`.
  - **Never copy:** `.sif` files, `biofilter_wrapper.nf`, Notion Markdown, test configs with LPC paths, `.vscode/`.
- [ ] **M3 Params (Claude):**
  - Every param goes in `nextflow_schema.json` (draft 2020-12, `$defs` groups, `allOf` order, type + description). Rename the output-dir param to `outdir`.
  - Add `plugins { id 'nf-schema@2.1.1' }` and call `validateParameters()` at the top of the workflow. If a newer 2.x is current when implementing, use it and update `CONVENTIONS.md`.
  - Remove the `biofilter_*` params and the optional `annotate` path that uses Biofilter (the Biofilter wrapper is not used for now); plots and top-hit tables are produced without gene annotations.
- [ ] **M4 Config (Claude):**
  - `manifest` with name, description, `homePage`, `version = '0.0.0' // x-release-please-version` and `nextflowVersion = '!>=24.04.3'`.
  - `process.container = 'pennbiobank/<x>:0.0.0' // x-release-please-version`.
  - Profiles `docker`, `singularity`, `test`, plus generic `slurm` and `lsf` with no queues.
  - `includeConfig 'conf/base.config'`.
- [ ] **M5 Processes (Claude):** every process gets one nf-core resource label and a `stub:` block. The stub run must pass: `nextflow run . -profile test -stub-run --outdir /tmp/stub`.
- [ ] **M6 Test data (Claude + Zach):**
  - Record provenance for every file in the old `test_data/`. Anything derived from PMBB is replaced.
  - Build a public dataset small enough for `core` CI. First follow "Reuse before you build" in the Test data rule above: search the inventory (`datasets.csv`, `usage.csv`) and the other pipeline repos' `tests/data/`, and reuse or move an existing dataset instead of copying it. Keep a dataset in-repo under `tests/data/` only if this pipeline alone uses it and it's 50 MB or less in total; otherwise build it in `pmbb-nf-toolkit-test-data` (exists since 2026-12-01; see its README) and fetch it from that repo's release assets with a cache. Record every dataset used in the inventory.
  - Write a feasibility entry in `tests/README.md`: dataset, source and licence, size, CI runtime, option used.
  - **If no option works, stop and escalate.** No v1.0.0 without public test data.
- [ ] **M7 nf-test (Claude):**
  - `nf-test init`.
  - A pipeline-level test tagged `core` on the test data. Snapshots for deterministic outputs; `nft-csv` / Groovy assertions for stochastic ones.
  - Extended cases go untagged.
  - Run `nf-test test --tag core` locally until it's green.
- [ ] **M8 Image (Claude):**
  - Build context is `docker/` only.
  - `FROM` is pinned to a version tag.
  - `docker build -t pennbiobank/<x>:0.0.0 docker/` succeeds locally.
  - Image rule: `ENV PATH` set, `procps` installed, `docker/smoke.sh` complete and run last in exec form.
  - `docker run --rm --entrypoint "" --user 54321:54321 -e HOME=/tmp pennbiobank/<x>:0.0.0 sh /usr/local/bin/nftk-smoke` passes.
- [ ] **M9 Site material (Claude, in `pmbb-nf-toolkit-site`):**
  - Old LPC test configs → `tests/<x>/<case>/params.yaml` (+ `checks.py` where the old test asserted outputs).
  - `tests/<x>/pipeline.json` with `{"repo": "pmbb-nf-toolkit-<x>-next", "validate_refs": ["main"]}`.
  - Reference/data paths → a `// <x>` block in `profiles/pmbb_references.config`.
- [ ] **M10 Docs and metadata (Claude):**
  - README from `templates/README_TEMPLATE.md` in the landing repo `pmbb-geno-pheno-toolkit`; tables via `schema_to_md.py`.
  - `docs/outputs.json` listing the output files and columns.
  - `toolkit.yml` (category, description, `platforms_tested: [local-docker]`).
  - `.zenodo.json`, `CITATION.cff`, `CLAUDE.md` (from the template; add pipeline-specific notes). Replace the placeholder description (`.zenodo.json` `description`, `CITATION.cff` `abstract`) with one sentence on what the pipeline does, and set its keywords. Creators: Zachary Rodriguez (ORCID) and Penn Medicine BioBank. These become the Zenodo record at v1.0.0; check them with a draft deposition before the swap.
- [ ] **M11 Scrub (Claude):** `pre-commit install && pre-commit run --all-files` is clean.
- [ ] **M12 First push and PRs (Zach pushes):**
  - First commit `feat: initial import from geno_pheno_workbench` goes straight to `main`; there's no ruleset while private.
  - Everything after that goes through PRs with conventional titles.
  - Done when CI is green and core CI wall time is ≤ 15 min.
- [ ] **M13 First release (Zach merges):** merge the release-please PR. Expected: tag `v0.1.0` and `pennbiobank/<x>:0.1.0`, with **no** `:latest` change.
- [ ] **M14 LPC report run (☁️ Zach):**
  - Run on the LPC as described in `ops/README.md` in the private pmbb-nf-toolkit-site repo (report run of `<x> <case> v0.1.0`).
  - Compare key outputs (top hits, row counts) with the last legacy workbench run of the same configuration.
  - Record differences in the release notes of the version that fixes them. Report-only: differences don't block anything.

