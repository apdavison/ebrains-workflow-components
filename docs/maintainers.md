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
3. **Publishes** to the public EBRAINS Data Proxy bucket: each new component version at its
   permanent URL, `ewl/components/<recipe>/<version>/<file>.cwl` (never overwritten), and the
   release's examples in its tag folder, `ewl/releases/<tag>/`, referencing the components by those
   URLs, exactly as a user's own workflow should.
4. **Writes the results back** into `components.yaml` and emits a `release-record.json`.
5. **Creates a GitLab Release** (git tag + release notes listing the new versions and their URLs).

Key principles:

- **The image is the versioning unit.** Several recipes can share one image (the five `morph-tool`
  recipes all build from the `morph-tool` image). When that image changes, all recipes sharing it
  are re-released together.
- **Versions are independent per recipe**, `MAJOR.MINOR` (no patch component), decoupled from any
  overall "library version".
- **Source CWLs are never digest-pinned in git.** Digests, `s:identifier`, `s:version`, and
  `s:dateCreated` exist only in the published CWLs, never in `tools/*.cwl`.
- **Releases are deterministic.** What a release contains depends only on the commit being
  released — not on the project's history, nor on whatever `:latest` points at. CI tags every image
  `:src-<tree>`, where `<tree>` is the git tree hash of the tool's `image/` directory, and never
  moves that tag (see [developers.md section 3](developers.md#3-wiring-the-tool-into-ci)). The
  release computes each tool's tree at its commit and pins the digest of the matching `:src-` tag.
- **Change detection is source-based.** A recipe is considered changed when its tool's tree at the
  commit differs from the `source_tree` recorded in `components.yaml`, or when its CWL differs from
  the recorded `cwl_blob` (a published version is never changed, so an edited CWL needs a new
  version). Recipes sharing an image share a version, so a change to any of their CWLs releases them
  all. Type `workflow` recipes have
  no image; they are re-released when a component they run is.

---

## 2. The manifest: `components.yaml`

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
| `bucket` | EBRAINS Data Proxy bucket the release publishes to: `ebrains-workflows`. |
| `host_org_id` | `@id` of the KG `Organization` that hosts the published files (EBRAINS AISBL), set as each `FileRepository`'s `hosted_by`. |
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
| `last_released` | The last released state: `version_id`, `release_date`, and (for tools) `image_digest` and `source_tree` (the tree hash of the `image/` directory that image was built from); `cwl_blob`, the git blob id of the CWL that was published; `null` if never released through the pipeline. `release_date` is reused to date-stamp unchanged recipes in a bundle. |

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
    identity back into `last_released`. A new tool that shares an image with recipes already
    released is the exception: the image is the versioning unit, so set its `current_version` to
    theirs, and it is released with them, at their next version.

5. **Nothing to do for PPD.** A dress rehearsal (section 5.2) looks up the same `recipe_id` on PPD,
    and copies the parent over from production if PPD doesn't have it.

### 3.4 Bucket visibility

The `ebrains-workflows` bucket is **public**, so every published CWL, and the URLs in the GitLab
Release's notes, are anonymously downloadable: no EBRAINS token is needed to fetch or run a released CWL.
(Publishing still requires the service account's credentials; only reads are open.)

---

## 4. The engine: `release/release.py`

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
| `--host <HOST>` | KG host override (default: `defaults.kg_host`). Use `core.kg-ppd.ebrains.eu` for tests: linked nodes missing there are copied from `defaults.kg_host` (section 5.2). |
| `--out-dir <DIR>` | Output directory for the files to publish (default: `<repo>/released`). |
| `--skip-image-tag` | Don't re-tag images in the registry (used by the dress rehearsal). |
| `--publish-prefix <PREFIX>` | Folder in the bucket to publish under (default: `ewl`). The dress rehearsal uses its own throwaway prefix. |
| `--skip-bucket-upload` | Don't upload to the Data Proxy. |

**What `--release` does, end to end.** First, a read-only **pre-flight check** resolves everything
the release will link to: each parent `WorkflowRecipe`, each recipe's previous version, the
pre-existing component versions a workflow lists in `has_parts`, and the host organization
(`defaults.host_org_id`). If any is missing, the release stops before writing anything and lists
them. It also refuses to run if any tool CWL doesn't reference its image as exactly
`<image>:latest`, the string it pins (the dry run reports this as an error), or if a new
component version's permanent path is already taken in the bucket. The check also notes
any author for whom no KG `Person` is found (one will be created). Then, per changed recipe:

1. **Re-tag the image** — tag the digest of its `:src-<tree>` image with the new version (skipped
   under `--skip-image-tag`).
2. **Register a new `WorkflowRecipeVersion`** in the KG — only for recipes whose image digest has
   changed or that have never been released, so only versions not yet in the KG are created (see
   below for unchanged recipes). The version carries openMINDS metadata:
   - `accessibility` = free access;
   - `format` = the CWL command-line-tool or workflow content type;
   - `full_documentation` / `homepage` = the GitLab blob of the CWL at the release tag;
   - `repository` = the version's own `FileRepository`, hosted by EBRAINS, whose `iri` is the Data
     Proxy API listing of the folder it's published in: a component version's permanent folder
     (`…/buckets/ebrains-workflows?prefix=ewl/components/<recipe>/<version>/`), or an example's
     folder in the release's tag folder;
   - `has_parts` = the component versions, for workflow recipes;
   - `short_name` = the recipe's key and version (e.g. `storage-bucket-push-file-0.2`), while the
     parent's is just the key;
   - `version_innovation`, `version_identifier`, `release_date`;
   - `developers` = the CWL's `s:author` entries, resolved to existing KG `Person` nodes by ORCID or
     by KG `@id`. An author not already in the KG gets a new `Person` (plus an `ORCID`, for an ORCID
     identifier) created in the release space (`kg_space`, default `computation`); a recipe with no
     `s:author` simply has no `developers`.
3. **Link the version into the parent recipe's `has_versions`.**
4. **Write what to publish** to `released/`, mirroring the bucket under `ewl/`:
   - `components/<recipe>/<version>/<file>.cwl` — every component version in the release, with its
     image pinned by digest and top-level `s:identifier`/`s:version`/`s:dateCreated` injected;
   - `releases/<tag>/examples/<example>/` — each example, pinned, with its `run:` targets rewritten
     to the component URLs (source CWLs keep relative paths), plus the other files git tracks in its
     directory (e.g. `inputs.yaml`), unchanged, and the examples' index, `examples/README.md`;
   - `releases/<tag>/README.md` — the URL of every component and example version in the release.
5. **Publish** to the Data Proxy (skipped under `--skip-bucket-upload`): components first, then the
   tag folder. Component versions are immutable: a file already published with identical content is
   skipped, and one with different content stops the release before anything is uploaded.
6. **Check the published examples** — `cwltool --validate` on each example's URL, anonymously,
   which fetches every component URL it references, as a user's runner would.
7. **Write back** the new `current_version` and `last_released` into `components.yaml`.
8. **Emit `released/releases/<tag>/release-record.json`** (also published in the tag folder) — the
   URL of every published version (`published`), and a record of exactly which KG nodes this run
   created (used for cleanup, see section 6).

Unchanged recipes get no new KG nodes: their components are written with their existing
`last_released` digest, version and `release_date`, so their files are identical to the ones
already published, and are skipped on upload.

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

- **KG writes go to PPD** (`core.kg-ppd.ebrains.eu`) instead of production. PPD is not synchronised
  from production regularly, so the release's pre-flight check (section 4) copies from production
  any node the release links to that PPD lacks: parent recipes,
  previous versions, pre-existing `has_parts` versions and the host organization. Each keeps its
  `@id` and space, and its own links to other nodes are copied as they are, without copying the
  nodes they point to. The copies mirror production, so they are listed in the release record under
  `synced` and left in place by the cleanup. Developers are not copied: an author whose `Person`
  isn't on PPD gets a new one, as the pre-flight notes, which the cleanup removes.
- **Production image tags are skipped** (`--skip-image-tag`).
- **The write-back commit, git tag, and GitLab Release go to a throwaway `release-test` branch**.

The bucket upload is real (it targets the same bucket), but everything goes under the rehearsal's
own throwaway folder, `ewl/releases/<tag>/rehearsal/` (`--publish-prefix`), never the permanent
component paths, and the examples it publishes reference the rehearsal's own copies. Everything else — dependency install, in-CI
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
  `main`, and passes the tag/SHA to the next job via a dotenv artifact.
- **`publish_release`** — creates the GitLab Release for `<TAG>` at the write-back commit, with
  `released/release-notes.md` (written by the release job) as its notes: the versions new in this
  release with their URLs, and a link to the release index.

Both jobs require the `docker-runner` tag; make sure a runner with that tag is available.

After the pipeline completes, verify: the GitLab Release exists, `components.yaml` on `main` shows
the bumped versions/digests, and the new `WorkflowRecipeVersion` nodes are present in the KG.

---

## 6. Cleaning up a test run

A `--release` run writes `released/releases/<tag>/release-record.json` listing every node it created (each
`WorkflowRecipeVersion` plus its `WebResource` and `FileRepository` children, and any `Person`/`ORCID`
nodes newly created for developer attribution). `release/cleanup_ppd_test.py` consumes that record and
deletes **exactly** those nodes, unlinking each version from its parent recipe's `has_versions` first,
and removing the run-created `Person`/`ORCID` nodes after the versions that reference them.
Pre-existing (resolved) `Person` nodes are never recorded, so cleanup never touches them, and nor
are the nodes a dress rehearsal copied from production (`synced` in the record).

```
python3 release/cleanup_ppd_test.py                       # dry run against the record
python3 release/cleanup_ppd_test.py --commit              # actually delete
python3 release/cleanup_ppd_test.py --version-id <ID> ... # clean specific versions with no record
```

- `--record <path>` — the `release-record.json` to consume (default: the one under
  `released/releases/<tag>/`, if there is exactly one). A rehearsal's record is also in its job
  artifacts and in its tag folder in the bucket.
- `--host <host>` — KG host (default: the record's host, else PPD).
- `--commit` — actually delete (default is a dry run).

---

## 7. Verification checklist

After a release (or dress rehearsal):

- **Dry run matched reality** — the recipes and versions the dry run predicted are what got created.
- **KG** — each expected `WorkflowRecipeVersion` exists, is linked from its parent recipe's
  `has_versions`, and has `full_documentation` pointing at the tag, and its own `repository` pointing
  at the folder it's published in.
- **Published files** — each new component version is under `ewl/components/<recipe>/<version>/`;
  the tag folder `ewl/releases/<tag>/` has the examples (with their `inputs.yaml`), `README.md` and
  `release-record.json`; every `run:` URL in a published example resolves (the release checks this
  with `cwltool --validate` after uploading).
- **Manifest** — `components.yaml` write-back shows the bumped `current_version` and updated
  `last_released` for the changed recipes only.
- **GitLab Release** — the tag exists, and the notes list the new versions, whose URLs download
  anonymously (the bucket is public — see §3.4).
- **Idempotency** — re-running a release with no source changes mints **no** new versions.
