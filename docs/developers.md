# Developers' guide — adding components and examples

This guide is for **developers** extending the library: adding a new tool, wiring it into CI, and
adding example workflows. For running workflows see [users.md](users.md); for publishing releases
see [maintainers.md](maintainers.md).

---

## 1. Architecture

The core abstraction is: **a CWL `CommandLineTool` wraps a CLI program that runs inside a
purpose-built Docker image.** Each tool lives under `tools/<tool>/` with a consistent layout:

- **`*.cwl`** — one `CommandLineTool` per operation (e.g. `simplify.cwl`, `convert-file.cwl`). Each:
  - declares a `DockerRequirement` pointing at an image under
    `docker-registry.ebrains.eu/workflow-components/<tool>`;
  - maps `inputs` to command-line positions/prefixes via `inputBinding`;
  - captures `stdout`/`stderr` and result files as `outputs`;
  - carries schema.org metadata (`s:author`, `s:keywords`, …) in a `$namespaces`/`$schemas` block
    at the bottom.
- **`image/`** — the Docker build context: a `Dockerfile`, the Python CLI script(s) it installs, and
  usually a `requirements.txt` (or spack `*.yaml`). The CLI script is `COPY`d in, `chmod +x`'d, and
  put on `PATH`; the CWL's `baseCommand` invokes it by name. Some tools ship **multiple Dockerfile
  variants** (`Dockerfile`, `Dockerfile_pip`, `Dockerfile-noesd`, …) — check `.gitlab-ci.yml` to see
  which one CI actually builds.
- **`test/`** — a CWL test `Workflow` plus `*.yaml` input files and small sample data, run by CI.

`examples/` holds full multi-step `Workflow`s that wire several `tools/` components together via
relative `run:` paths and `outputSource` data flow (see
[`examples/demonstrator_workflow.cwl`](../examples/demonstrator_workflow.cwl), and
[users.md section 4](users.md#4-building-your-own-workflow-from-components) for a step-by-step
explanation of how workflows are composed from the components).

Several tools talk to EBRAINS services and require an **EBRAINS IAM/OIDC bearer token** passed in as
a workflow input (e.g., the `kg` and `storage` tools); the `kg` tool uses `fairgraph` to resolve KG
dataset UUIDs to downloadable files.

---

## 2. Adding a new tool

### 2.1 Create the directory layout

```
tools/<tool>/
  <operation>.cwl        # one CommandLineTool per operation
  image/
    Dockerfile           # or a named variant
    <cli>.py             # the CLI the CWL invokes
    requirements.txt     # (if pip-based)
  test/
    test.cwl             # a test Workflow
    <inputs>.yaml        # inputs for the test
    <sample data>        # small fixtures
```

### 2.2 Write the image

Put your CLI script and its dependencies under `image/`. The Dockerfile should `COPY` the script in,
make it executable, and put it on `PATH` so the CWL can call it by name. Build and push manually
while iterating during development (CI normally does this — see section 3):

```bash
cd tools/<tool>/image
docker build -f <Dockerfile-variant> -t docker-registry.ebrains.eu/workflow-components/<tool> .
docker push docker-registry.ebrains.eu/workflow-components/<tool>
```

### 2.3 Write the CWL

Model it on an existing tool such as
[`tools/kg/download_KG_datafile.cwl`](../tools/kg/download_KG_datafile.cwl). Requirements:

- **Reference the image by tag**, e.g.
  `dockerPull: docker-registry.ebrains.eu/workflow-components/<tool>:latest`. Source CWLs are always
  tag-based; the release process rewrites this to a `@sha256:` digest in the released copy.
- **Do not** add top-level `s:identifier`, `s:version`, or `s:dateCreated`. Those are identity fields
  injected **only** into released, digest-pinned copies. Keeping the source CWLs identity-free avoids
  confusion about which version a working-tree file represents.
- **Do** include the metadata block: `s:keywords`, `s:author` (with each author's ORCID as their
  nested `s:identifier`), `s:codeRepository`, `s:programmingLanguage`, and the trailing
  `$namespaces` / `$schemas` declarations. At release time each `s:author` becomes a `developer` on
  the KG recipe version: give a real ORCID (or a KG `Person` `@id`) so it resolves to the canonical
  KG `Person`; an identifier not found in the KG gets a fresh `Person` created from the name in the
  release space.
- Give the tool a clear `label` and, where useful, a `doc:` — these become the KG version's
  `description` at release time.

### 2.4 Add a test

Provide a `test/` with a small CWL `Workflow`, an inputs YAML, and tiny sample data, runnable exactly
as CI runs it (see §4).

---

## 3. Wiring the tool into CI

CI (GitLab, `.gitlab-ci.yml`) has `build`, `test`, and `release` stages. Image builds are
**change-gated**: a tool's image is only rebuilt when one of the files explicitly listed in its build
job changes. There is no catch-all rule, so when you **add** a tool you **must** add specific entries
for it to `.gitlab-ci.yml`, or CI will silently skip it. Changing an existing tool's files needs no CI
edit, unless you add or rename a file that goes into the image — that file must then be added to the
job's `changes:` list.

Add two jobs, modelled on the existing `build_kg_image` / `test_*` jobs:

- **`build_<tool>_image`** (stage `build`) — builds and pushes the image. Its `changes:` rule must
  list the **specific** Dockerfile/requirements/CLI files that should trigger a rebuild, and it must
  carry the release guard so it doesn't run during release pipelines. The guard is needed because
  `changes:` only filters pipelines started by a push or merge request; for pipelines started
  manually with **Run pipeline** — which is how releases are triggered — GitLab treats every
  `changes:` rule as matched. Without the guard, a release pipeline would rebuild and push every
  image, moving the `:latest` digests that the release is in the middle of reading and pinning:

  ```yaml
  build_<tool>_image:
    stage: build
    rules:
      - if: $RELEASE_DRY_RUN || $RELEASE
        when: never
      - changes:
        - tools/<tool>/image/Dockerfile
        - tools/<tool>/image/requirements.txt
        - tools/<tool>/image/<cli>.py
    tags:
      - shell-runner
    script:
      - cd tools/<tool>/image
      - docker build -f Dockerfile -t docker-registry.ebrains.eu/workflow-components/<tool> .
      - docker login -u $DOCKER_REGISTRY_USER -p $DOCKER_REGISTRY_SECRET docker-registry.ebrains.eu
      - docker push docker-registry.ebrains.eu/workflow-components/<tool>
  ```

- **`test_<tool>_components`** (stage `test`) — runs the tool's CWL inside the freshly built image
  with `cwltool --no-container` (the deps are already present in the image), also guarded against
  release pipelines:

  ```yaml
  test_<tool>_components:
    image: docker-registry.ebrains.eu/workflow-components/<tool>
    tags:
      - docker-runner
    stage: test
    rules:
      - if: $RELEASE_DRY_RUN || $RELEASE
        when: never
      - when: on_success
    script:
      - cd tools/<tool>/test
      - cwltool --no-container test.cwl <inputs>.yaml
  ```

> **If you forget the `changes:` rule, CI never rebuilds your image** — tests then run against a
> stale (or missing) image. Keep the file list in the rule in sync with what actually affects the
> image.

---

## 4. Registering the tool in the release process

Add an entry for the recipe in `components.yaml` so it can be versioned and registered in the KG.
See [maintainers.md section 2](maintainers.md#2-the-manifest--componentsyaml) for the full field reference;
the essentials for a new tool:

```yaml
  <recipe-name>:
    type: tool
    cwl: tools/<tool>/<operation>.cwl
    image: docker-registry.ebrains.eu/workflow-components/<tool>
    recipe_id: <stable WorkflowRecipe @id in the KG>
    current_version: "0.1"
    last_released: null
```

- `recipe_id` must be a **stable parent `WorkflowRecipe`** that already exists in the KG. If none
  exists yet, a maintainer of this repository (someone with KG write access to the `computation`
  space) creates one and records its `@id` here before the first release — see
  [maintainers.md section 3.3](maintainers.md#33-recipe-parents-in-the-kg) for the procedure.
- **The image is the versioning unit.** If several operations share one image, list them as separate
  recipes (each is an independently usable `CommandLineTool` / KG `WorkflowRecipe`) — the five
  `morph-tool` recipes are the example. They all build from the `morph-tool` image and are
  re-released together whenever that image changes.

---

## 5. Adding an example workflow

Example workflows live under `examples/` as CWL `Workflow`s that chain `tools/` components.
[`examples/demonstrator_workflow.cwl`](../examples/demonstrator_workflow.cwl) is the reference.

- Reference each step's tool with a **relative `run:` path**, e.g. `run: ../tools/kg/download_KG_datafile.cwl`.
- Connect steps with `outputSource` (a step output feeds the next step's input).
- Expose an EBRAINS `token` input and thread it into any `kg`/`storage` steps.
- Provide an `inputs.yaml` alongside it (never commit a real token — see §6).

To register the example for release, add it under the `examples:` section of `components.yaml` with
`type: workflow` (no `image`). Workflow recipes carry `has_parts` referencing their component
versions, and the released bundle repoints their `run:` targets to the pinned component copies.

---

## 6. Local build/test loop

Create a Python venv and install `cwltool` (the reference `cwl-runner`).

```bash
# run a tool's test exactly as CI does — no container, deps already present
cd tools/<tool>/test
cwltool --no-container test.cwl <inputs>.yaml

# run a tool inside its Docker image (default behaviour; uses the DockerRequirement)
cwltool tools/<tool>/<operation>.cwl <inputs>.yaml

# debug a failing run
cwltool --debug <tool>.cwl <inputs>.yaml
```

See [users.md](users.md) for running full example workflows.

---

## 7. Secrets and pre-commit

Because EBRAINS tokens appear throughout as plain workflow inputs, a `detect-secrets` pre-commit
hook guards against accidentally committing a real one. `pre-commit` installs its own copy of
`detect-secrets` for the hook, but running `detect-secrets` directly (e.g. to update the baseline)
needs it in your environment too (keep the version in step with the `rev` in
`.pre-commit-config.yaml`). Per clone:

```bash
pip install pre-commit detect-secrets==1.5.0 && pre-commit install
pre-commit run --all-files                              # scan everything on demand
detect-secrets scan --baseline .secrets.baseline        # update the baseline after a verified false positive
```

Never commit a real token in an `inputs.yaml`. Result/data files (`*.json`, `*.npz`, `*.pdf`,
`*.nix`, `*.ibw`, and similar) are git-ignored.

---

## 8. CI at a glance

- **Canonical CI is EBRAINS GitLab** (`gitlab.ebrains.eu/workflows/components`).
- **Merge requests** run only the `test` stage.
- **Push to a build-relevant path** rebuilds just the affected image (change-gating).
- **Release pipelines** (`RELEASE_DRY_RUN` / `RELEASE`) run only the `release` stage; `build_*` and
  `test_*` jobs are excluded by their `$RELEASE_DRY_RUN || $RELEASE → when: never` guards. See
  [maintainers.md](maintainers.md) for the release side.
