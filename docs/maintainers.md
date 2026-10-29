# Maintainers' guide — making a release

This is the documentation for **maintainers** who publish releases of the component library. It
covers the release model, the `components.yaml` manifest, the one-time infrastructure setup, the
`release/release.py` engine, how to run a release (and a safe dress rehearsal) through GitLab CI,
and how to clean up a test run.

If you only want to *run* workflows, see [users.md](users.md). If you want to *add or change* a
component, see [developers.md](developers.md).

---

## 1. The release model

During development, a tool's CWL refers to its Docker image by a **mutable tag**
(`dockerPull: docker-registry.ebrains.eu/workflow-components/kg:latest`). Tags move; they are not a
durable record of *what exactly ran*.

A **release** turns the current state of the library into a durable, reproducible, and citable
artifact. For each recipe that has changed since its last release, the release:

1. **Pins the image by digest** — resolves the image built from the source at the commit being
   released (its `:src-<tree>` tag, see below), tags that digest with the new version, and rewrites
   the released CWL to `dockerPull: <image>@sha256:<digest>`.
2. **Registers a `WorkflowRecipeVersion`** node in the EBRAINS Knowledge Graph (KG), linked to a
   stable parent `WorkflowRecipe`.
3. **Publishes a digest-pinned bundle** of all the CWLs to an EBRAINS Data Proxy bucket.
4. **Writes the results back** into `components.yaml` and emits a `release-record.json`.
5. **Creates a GitLab Release** (git tag + release notes + asset links to the bucket).

Key principles:

- **The image is the versioning unit.** Several recipes can share one image (the five `morph-tool`
  recipes all build from the `morph-tool` image). When that image changes, all recipes sharing it
  are re-released together.
- **Versions are independent per recipe**, `MAJOR.MINOR` (no patch component), decoupled from any
  overall "library version".
- **Source CWLs are never digest-pinned in git.** Digests, `s:identifier`, `s:version`, and
  `s:dateCreated` exist only in the released bundle, never in `tools/*.cwl`.
- **Releases are deterministic.** What a release contains depends only on the commit being
  released — not on the project's history, nor on whatever `:latest` points at. CI tags every image
  `:src-<tree>`, where `<tree>` is the git tree hash of the tool's `image/` directory, and never
  moves that tag (see [developers.md section 3](developers.md#3-wiring-the-tool-into-ci)). The
  release computes each tool's tree at its commit and pins the digest of the matching `:src-` tag.
- **Change detection is source-based.** A recipe is considered changed when its tool's tree at the
  commit differs from the `source_tree` recorded in `components.yaml`. Type `workflow` recipes have
  no image; they are re-released when a component they run is.

---

## 2. The manifest — `components.yaml`

`components.yaml` at the repo root is the single source of truth: the release engine reads it to
learn which recipes exist and their current state, and writes back the outcome of each release. It
has a `defaults` block and two recipe sections, `components` (reusable building blocks) and
`examples` (demonstration workflows).

### `defaults`

| Key | Meaning |
|---|---|
| `registry` | Image registry base, `docker-registry.ebrains.eu/workflow-components`. |
| `repo_url` | Source repo; release builds homepage/documentation/repository URLs at the release tag from this. |
| `kg_host` | KG host — `core.kg.ebrains.eu` (production). Override with `--host` (e.g. PPD) for tests. |
| `kg_space` | fairgraph space for the recipe/version nodes: `computation`. |
| `bucket` | EBRAINS Data Proxy bucket the pinned bundle is uploaded to: `ebrains-workflows`. |
| `host_org_id` | `@id` of the KG `Organization` that hosts the bundle (EBRAINS AISBL), set as each `FileRepository`'s `hosted_by`. |
| `next_version` | Default next-release version policy: `auto` = minor bump. |

### Per-recipe fields

| Field | Meaning |
|---|---|
| `type` | `tool` (a `CommandLineTool` built from a Docker image) or `workflow` (composes other recipes; no image of its own). |
| `cwl` | Path to the source CWL |
| `image` | Bare image repo, no tag/digest (type `tool` only; omitted for workflows). |
| `recipe_id` | Stable `WorkflowRecipe` `@id` (the parent), shared across all versions of this recipe. |
| `current_version` | This recipe's independent version, `MAJOR.MINOR`. **Quote it** (`"0.1"`) so YAML doesn't read it as a float. |
| `next_version` | *(optional)* Version for this recipe's next release; omit to inherit `defaults.next_version`. Set an explicit quoted value (e.g. `"1.0"`) to override for the next release only. |
| `last_released` | The last released state: `version_id`, `release_date`, and (for tools) `image_digest` and `source_tree` (the tree hash of the `image/` directory that image was built from); `null` if never released through the pipeline. `release_date` is reused to date-stamp unchanged recipes in a bundle. |

When you want to force a specific version (e.g. a `1.0`), set that recipe's `next_version` before
triggering the release. Otherwise `auto` bumps the minor component.

---

## 3. One-time setup (prerequisites)

These need to exist before a release can run. They are set up once and rarely change.

### 3.1 Service account

Releases authenticate to both the KG and the Data Proxy with a single EBRAINS service account
(`ewl-automation`). One account, one token: fairgraph's `client.token` is reused as the Data Proxy
bearer token, so the same credentials cover KG writes and bucket uploads.

The account needs:

- **KG:** `CREATE`, `WRITE`, and `DELETE` on the `computation` space, on **both** production
  (`core.kg.ebrains.eu`) and PPD (`core.kg-ppd.ebrains.eu`).
- **Data Proxy bucket:** Editor on the `ebrains-workflows` collab, **and** the **`team` scope
  configured as a *default* scope** on the OIDC client.

### 3.2 GitLab CI variables

Set these as **masked, protected** CI/CD variables on the project. They are only exposed to jobs
running on protected branches (see section 5).

| Variable | Purpose |
|---|---|
| `EBRAINS_CLIENT_ID` / `EBRAINS_CLIENT_SECRET` | The service account (KG + bucket). |
| `DOCKER_REGISTRY_USER` / `DOCKER_REGISTRY_SECRET` | Registry credentials (also used by the build jobs) — used here to read digests and re-tag images. |
| `RELEASE_TOKEN` | A project access token with `write_repository`, used to push the write-back commit and let release-cli create the tag. **It must be allowed to push the protected `main` branch.** |

The write-back commit is authored as the user who triggered the pipeline, via the predefined
`GITLAB_USER_NAME` / `GITLAB_USER_EMAIL` variables — no extra configuration needed.

### 3.3 Recipe parents in the KG

Every recipe needs a stable parent `WorkflowRecipe` `@id` recorded in its `recipe_id` field
*before* its first release — each new `WorkflowRecipeVersion` is linked into that parent's
`has_versions`. All recipes currently in `components.yaml` already have `recipe_id`s.

The two node types are handled differently:

- **`WorkflowRecipe` (the parent) — created once, by hand.** The release engine never creates
  parents; it looks up `recipe_id` in the KG and fails if the node doesn't exist.
- **`WorkflowRecipeVersion` — created by the release, never by hand.** Its `@id` is generated when the
  release registers it and is written back into `components.yaml` (`last_released.version_id`).

When a developer adds a new recipe to `components.yaml` (see
[developers.md section 4](developers.md#4-registering-the-tool-in-the-release-process)), set up its
parent before the next release:

1. **Check whether a parent already exists.** Search the KG (e.g. in the
   [KG Editor](https://editor.kg.ebrains.eu)) for a `WorkflowRecipe` with the tool's name — some tools
   were registered manually before the release pipeline existed. If one exists, use its `@id` and skip
   to step 3.
2. **Create the parent in the production KG**, in the `computation` space, with an account that has
   write access to it. openMINDS requires `full_name`, `short_name`, `description`, and `developers`
   (plus `has_versions`, which the first release fills in). The `full_name` is copied onto every
   version the release registers. With fairgraph:

   ```python
   from fairgraph import KGClient
   from fairgraph.openminds.computation import WorkflowRecipe
   from fairgraph.openminds.core import Person

   # pass host explicitly: KGClient defaults to PPD
   client = KGClient(host="core.kg.ebrains.eu", token="<EBRAINS token>")
   recipe = WorkflowRecipe(
       full_name="Elephant Butterworth filter",
       short_name="elephant-butterworth-filter",   # the recipe's key in components.yaml
       description="Apply a Butterworth filter to a Neo data file using Elephant.",
       developers=[Person.from_id("<KG Person @id>", client, release_status="any")],
   )
   recipe.save(client, space="computation", recursive=False)
   print(recipe.id)
   ```

   Alternatively, create a new `WorkflowRecipe` instance in the `computation` space in the KG Editor
   with the same fields, and copy its `@id` after saving.
3. **Record the `@id` in `recipe_id`**, in the full form used by the existing entries
   (`https://kg.ebrains.eu/api/instances/<uuid>`).
4. **Set `current_version`** to the version the first release should carry (normally `"0.1"`) and
   `last_released: null`. The first release registers exactly that version (no bump) and writes its
   identity back into `last_released`.
5. **Before a dress rehearsal, check that the parent exists on PPD.** A dress rehearsal
   (section 5.2) looks up the same `recipe_id` on PPD. PPD is supposed to be synchronised from
   production regularly, but this should be checked: if the parent is missing on PPD, copy it over
   from production with the same `@id` (see section 5.2).

### 3.4 Bucket visibility

The `ebrains-workflows` bucket is **public**, so the GitLab Release's asset links to the bundle and
`release-record.json` are anonymously downloadable — no EBRAINS token needed to fetch a released
CWL. (Uploading the bundle still requires the service account's credentials; only reads are open.)

---

## 4. The engine — `release/release.py`

The CI jobs are thin wrappers around `release/release.py`. You can also run it locally against PPD
for debugging (with the service account env vars set).

```
python3 release/release.py --dry-run                 # preview; ZERO side effects
python3 release/release.py --release --tag <TAG>     # perform a release
```

Flags:

| Flag | Meaning |
|---|---|
| `--dry-run` / `--release` | Mutually exclusive; one is required. |
| `--tag <TAG>` | Release tag, e.g. `release-2026.06.30` (required with `--release`). |
| `--host <HOST>` | KG host override (default: `defaults.kg_host`). Use `core.kg-ppd.ebrains.eu` for tests. |
| `--out-dir <DIR>` | Pinned-bundle output directory (default: `<repo>/released`). |
| `--skip-image-tag` | Don't re-tag images in the registry (used by the dress rehearsal). |
| `--skip-bucket-upload` | Don't upload the bundle to the Data Proxy. |

**What `--release` does, end to end.** First, a read-only **pre-flight check** resolves everything
the release will link to: each parent `WorkflowRecipe`, each recipe's previous version, the
pre-existing component versions a workflow lists in `has_parts`, and the host organization
(`defaults.host_org_id`). If any is missing, the release stops before writing anything and lists
them. It also refuses to run if any tool CWL doesn't reference its image as exactly
`<image>:latest`, the string it pins (the dry run reports this as an error). The check also notes
any author for whom no KG `Person` is found (one will be created). Then, per changed recipe:

1. **Re-tag the image** — tag the digest of its `:src-<tree>` image with the new version (skipped
   under `--skip-image-tag`).
2. **Register a new `WorkflowRecipeVersion`** in the KG — only for recipes whose image digest has
   changed or that have never been released, so only versions not yet in the KG are created (see
   below for unchanged recipes). The version carries openMINDS metadata:
   - `accessibility` = free access;
   - `format` = the CWL command-line-tool or workflow content type;
   - `full_documentation` / `homepage` = the GitLab blob of the CWL at the release tag;
   - `repository` = a `FileRepository` whose `iri` is the Data Proxy API listing of the release
     folder (`…/buckets/ebrains-workflows?prefix=ewl/releases/<tag>/`), hosted by EBRAINS;
   - `has_parts` = the component versions, for workflow recipes;
   - `version_innovation`, `short_name`, `version_identifier`, `release_date`;
   - `developers` = the CWL's `s:author` entries, resolved to existing KG `Person` nodes by ORCID or
     by KG `@id`. An author not already in the KG gets a new `Person` (plus an `ORCID`, for an ORCID
     identifier) created in the release space (`kg_space`, default `computation`); a recipe with no
     `s:author` simply has no `developers`.
3. **Link the version into the parent recipe's `has_versions`.**
4. **Write the digest-pinned bundle** to `released/` — every released CWL with its image pinned by
   digest and top-level `s:identifier`/`s:version`/`s:dateCreated` injected. Workflow `run:` targets
   resolve to the pinned copies within the bundle. Each example also brings the other files git
   tracks in its directory (e.g. `inputs.yaml`), unchanged, and the bundle includes the examples'
   index, `examples/readme.md`.
5. **Upload the bundle** to the Data Proxy at `ewl/releases/<tag>/` (skipped under
   `--skip-bucket-upload`).
6. **Write back** the new `current_version` and `last_released` into `components.yaml`.
7. **Emit `released/release-record.json`** — a record of exactly which KG nodes this run created
   (used for cleanup, see section 6).

Unchanged recipes get no new KG nodes: they are carried into the bundle with their existing
`last_released` digest, version, and `release_date`, so a bundle is always internally complete and
consistent.

---

## 5. Running a release through CI

Releases are triggered from the GitLab UI (**Build → Pipelines → New pipeline**) by setting pipeline
variables. The image jobs are automatically excluded from release pipelines.

> **Wait for the `main` pipeline.** A release resolves each image through the `:src-<tree>` tag for
> the source at its commit, which only the `main` pipeline pushes. Until that tag exists, the dry
> run reports the image as "not built", and a release refuses to run before writing anything.

If the dry run reports "not built":

| Cause | What to do |
|---|---|
| The `main` pipeline for the commit is still running | Wait for it to finish, then repeat the dry run. |
| The `main` pipeline failed (a build error or a failing test; images are only pushed once their test passes) | Fix the problem on `main` with a new commit, wait for its pipeline, and release from that commit. |
| No `main` pipeline ran for the commit (cancelled, skipped, or a runner outage) | Run a pipeline on `main` with no variables. This is safe: it builds only images whose `:src-` tag is missing and reuses the rest. |
| The release is run from a branch other than `main`, with image source that isn't on `main` | MR and branch pipelines never push images, so that source has never been published. Merge first, then release. (This means a dress rehearsal can't exercise unmerged image changes.) |
| A local dry run with commits not yet pushed | Push, wait for the `main` pipeline, and repeat. |

> **Protected branch requirement:** the masked/protected CI variables are only exposed on protected
> branches. Run the release pipeline on a protected branch (normally `main`; temporarily protect the
> branch you are testing from if needed).

### 5.1 Dry run first (no side effects)

Run a pipeline with:

- `RELEASE_DRY_RUN` = `true`

The `release_dry_run` job prints what a real release *would* change — which images changed, which
recipes would get new versions, and the version numbers — while making **no** image tags, KG nodes,
bucket uploads, manifest write-back, or GitLab Release. Use this to sanity-check before the real run.

### 5.2 Dress rehearsal (`RELEASE_TEST`)

Before running a real release for the first time after a change to the process — or to test an
end-to-end release from a feature branch without polluting production — run a **dress rehearsal**.

Run a pipeline with:

- `RELEASE` = `true`
- `RELEASE_TEST` = `true`

`RELEASE_TEST` is a modifier on a normal release. It changes three things:

- **KG writes go to PPD** (`core.kg-ppd.ebrains.eu`) instead of production. PPD is supposed to be
  synchronised from production regularly, so that recipe parents, previous versions, and developers'
  `Person`/`ORCID` nodes resolve there too, but this should be checked before each rehearsal. The
  release's pre-flight check (section 4) reports any missing parent or linked version without
  writing anything. Copy missing nodes from production to PPD with the same `@id`s — the KG API
  creates a node with a given `@id` via `POST /v3/instances/<uuid>?space=<space>`. A missing ORCID
  link shows up only as a pre-flight note that a `Person` will be created; copy those too.
- **Production image tags are skipped** (`--skip-image-tag`).
- **The write-back commit, git tag, and GitLab Release go to a throwaway `release-test` branch**.

The bucket upload is real (it targets the same bucket). Everything else — dependency install, in-CI
registry auth, KG registration, dotenv threading, release-cli — runs exactly as in a real release,
so this exercises the whole pipeline.

Clean up the PPD nodes afterward (section 6), and delete the throwaway `release-test` branch, tag, and
Release.

### 5.3 Real release

Run a pipeline with:

- `RELEASE` = `true`
- *(optional)* `RELEASE_TAG` = `release-YYYY.MM.DD` (defaults to `release-<today>`)

Two jobs run in the `release` stage:

- **`release`** — installs dependencies, runs `release/release.py --release --tag <TAG>`, commits the
  `components.yaml` write-back (`Release <TAG> [skip ci]`, so it doesn't retrigger CI), pushes it to
  `main`, and passes the tag/SHA/bucket URL to the next job via a dotenv artifact.
- **`publish_release`** — creates the GitLab Release for `<TAG>` at the write-back commit, with asset
  links to the bundle and `release-record.json` on the bucket.

Both jobs require the `docker-runner` tag; make sure a runner with that tag is available.

After the pipeline completes, verify: the GitLab Release exists, `components.yaml` on `main` shows
the bumped versions/digests, and the new `WorkflowRecipeVersion` nodes are present in the KG.

---

## 6. Cleaning up a test run

A `--release` run writes `released/release-record.json` listing every node it created (each
`WorkflowRecipeVersion` plus its `WebResource` and `FileRepository` children, and any `Person`/`ORCID`
nodes newly created for developer attribution). `release/cleanup_ppd_test.py` consumes that record and
deletes **exactly** those nodes, unlinking each version from its parent recipe's `has_versions` first,
and removing the run-created `Person`/`ORCID` nodes after the versions that reference them.
Pre-existing (resolved) `Person` nodes are never recorded, so cleanup never touches them.

```
python3 release/cleanup_ppd_test.py                       # dry run against the record
python3 release/cleanup_ppd_test.py --commit              # actually delete
python3 release/cleanup_ppd_test.py --version-id <ID> ... # clean specific versions with no record
```

- `--record <path>` — the `release-record.json` to consume (default
  `released/release-record.json`).
- `--host <host>` — KG host (default: the record's host, else PPD).
- `--commit` — actually delete (default is a dry run).

---

## 7. Verification checklist

After a release (or dress rehearsal):

- **Dry run matched reality** — the recipes and versions the dry run predicted are what got created.
- **KG** — each expected `WorkflowRecipeVersion` exists, is linked from its parent recipe's
  `has_versions`, and has `full_documentation`/`repository` pointing at the tag and bucket.
- **Bundle** — `released/` contains a digest-pinned copy of every recipe's CWL, and each example's
  `inputs.yaml`; workflow `run:` targets resolve within the bundle; the same files are present under
  `ewl/releases/<tag>/` in the bucket.
- **Manifest** — `components.yaml` write-back shows the bumped `current_version` and updated
  `last_released` for the changed recipes only.
- **GitLab Release** — the tag, notes, and asset links exist, and the bucket links download
  anonymously (the bucket is public — see §3.4).
- **Idempotency** — re-running a release with no source changes mints **no** new versions.
