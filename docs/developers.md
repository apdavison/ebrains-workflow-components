# Developers' guide — adding components and examples

This guide is for **developers** extending the library: adding a new tool, wiring it into CI, and
adding example workflows. For running workflows see [users.md](users.md); for publishing releases
see [maintainers.md](maintainers.md).

---

## 1. Architecture

The core abstraction is: **a CWL `CommandLineTool` wraps a CLI program that runs inside a
purpose-built Docker image.** Each tool lives under `tools/<tool>/` with a consistent layout:

- **`*.cwl`** — one `CommandLineTool` per operation (e.g., `simplify.cwl`, `convert-file.cwl`). Each:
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
- **`test/`** — a CWL test `Workflow` plus `*.yaml` input files and small sample data, run by CI,
  and optionally `test/unit/` with pytest unit tests. Tests live outside `image/`, so changing them
  doesn't change the image's source tree, and doesn't trigger a new release.

`examples/` holds full multi-step `Workflow`s that wire several `tools/` components together via
relative `run:` paths and `outputSource` data flow (see
[`examples/butterworth-wavelet/demonstrator_workflow.cwl`](https://gitlab.ebrains.eu/workflows/ewl/-/blob/main/examples/butterworth-wavelet/demonstrator_workflow.cwl), and
[users.md section 5](users.md#5-building-your-own-workflow-from-components) for a step-by-step
explanation of how workflows are composed from the components).

Several tools talk to EBRAINS services and require an **EBRAINS IAM/OIDC bearer token** passed in as
a workflow input (e.g., the `kg` and `storage` tools); the `kg` tool uses `fairgraph` to resolve KG
dataset UUIDs to downloadable files. Keep the token off the command line, where `ps` and cwltool's
log would show it: stage it in a file with `InitialWorkDirRequirement` and pass the file's name to
the tool, and mark the input as a secret with the `cwltool:Secrets` hint
([`tools/storage/bucket_push_file.cwl`](https://gitlab.ebrains.eu/workflows/ewl/-/blob/main/tools/storage/bucket_push_file.cwl)
shows both).

---

## 2. Adding a new tool

### 2.1 Create the directory layout

```
tools/<tool>/
  <operation>.cwl        # one CommandLineTool per operation
  image/
    Dockerfile           # or a named variant
    <cli>.py             # the CLI the CWL invokes
    requirements.txt     # top-level dependencies (if pip-based; see 2.2)
    requirements.txt.lock
  test/
    test.cwl             # a test Workflow
    <inputs>.yaml        # inputs for the test
    <sample data>        # small fixtures
    unit/                # optional pytest unit tests
      test_<module>.py
      test_cwl_cli.py    # checks the CWL files against the CLI (see 2.4)
      requirements.txt   # optional test-only packages
```

### 2.2 Write the image

Put your CLI script and its dependencies under `image/`. The Dockerfile should `COPY` the script in,
make it executable, and put it on `PATH` so the CWL can call it by name. Everything under `image/`
is the image's source: CI identifies the image by the git tree hash of that directory (see section
3), so keep files that don't belong in the image elsewhere. The image needs only the tool and its
own dependencies: tests run with a cwltool outside the image, so don't install cwltool in it.

**Pin everything, so that rebuilding the image gives the same result:**

- **Base image:** use an exact version in `FROM`, e.g., `python:3.11.11-slim`, not `python:3.11`.
- **Dependencies:** keep two files.
    - **The top-level file** lists what the tool itself needs, with version ranges where they
      matter: `requirements.txt` for pip, or `environment.yml` for conda.
    - **The lock file** pins every package: `requirements.txt.lock`, or `conda-linux-64.lock` for
      conda.
    - **The Dockerfile installs only the lock file**, e.g., `pip install --no-cache-dir -r
      requirements.txt.lock`. Don't upgrade pip in the Dockerfile either.
- **After changing the top-level file**, regenerate the lock, and review its diff before
    committing:

    ```bash
    tools/relock.sh <tool>            # CONTAINER_ENGINE=podman tools/relock.sh <tool> for Podman
    ```

    The script resolves the top-level file inside the tool's own base image, for `linux/amd64`, and
    writes the lock. It doesn't build the image, and it's only needed after changing
    dependencies. It needs Docker or Podman, a POSIX shell and network access, but not Python.

While iterating, build locally using any Docker tag, and point the CWL's `dockerPull` at it:

```bash
cd tools/<tool>/image
docker build -f <Dockerfile-variant> -t docker-registry.ebrains.eu/workflow-components/<tool>:<tag> .
# in tools/<tool>/<operation>.cwl, while developing:
#   dockerPull: docker-registry.ebrains.eu/workflow-components/<tool>:<tag>
```

When you're ready to create a merge request, set the Docker tag to `:latest` (see section 2.3).

**Never push a `:src-*` tag by hand.** A `:src-<tree>` tag asserts that the image was built by CI
from exactly that source tree; releases pin it as such, and CI never overwrites an existing one.

### 2.3 Write the CWL

Model it on an existing tool such as
[`tools/kg/download_KG_datafile.cwl`](https://gitlab.ebrains.eu/workflows/ewl/-/blob/main/tools/kg/download_KG_datafile.cwl). Requirements:

- **Reference the tool's image as `:latest`**:
  `dockerPull: docker-registry.ebrains.eu/workflow-components/<tool>:latest`. The release rewrites
  exactly this string to a `@sha256:` digest in the released copy. While developing you can point it
  at another tag (section 2.2), but it must be `:latest` by the time the change is merged. The
  `check_cwl_images` CI job fails until it is, and a release refuses to run rather than publish a
  CWL it can't pin.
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
as CI runs it (see §6).

You can also add **unit tests** for the tool's code, with pytest, in `test/unit/`. They are kept
outside `image/` on purpose: changing a test doesn't change the image's source tree, so it doesn't
cause a new release.

- **Where they run:** CI runs them inside the tool's image, so they test the code as packaged.
  The image's code directory (`/usr/src/app` in most images) is on `PYTHONPATH`, so tests import
  the tool's modules directly (e.g., `from utils import load_data`). Keep scripts importable:
  argument parsing and side effects belong under `if __name__ == "__main__":`.
- **Fixtures:** the tool's whole `test/` directory is mounted read-only, so unit tests can reuse
  the workflow test's sample data, e.g., `Path(__file__).resolve().parent.parent / "<file>"`.
  Write any output to a temporary directory (pytest's `tmp_path`).
- **CWL files:** the tool's directory is also mounted read-only, at `/tool`, and the `TOOL_DIR`
  environment variable points to it, so unit tests can read the tool's CWL files, e.g.,
  `Path(os.environ["TOOL_DIR"]) / "<tool>.cwl"`.
- **Shared helpers:** the repository's `testing/` directory is mounted read-only at `/testing`,
  which is on `PYTHONPATH`, so unit tests can import the helpers in it (see below).
- **Dependencies:** pytest is installed for the test run only, in a throwaway container, not in
  the image. Put any extra test-only packages in `test/unit/requirements.txt`; they are installed
  the same way. Packages that the image already contains are used as they are.
- **No network:** don't rely on network access or tokens. Replace external services with fakes,
  using pytest's `monkeypatch`; `tools/kg/test/unit/` and `tools/storage/test/unit/` are examples.

**Check the CWL files against the CLI.** A CWL file and the argument parser of the script it runs
are written separately, and a mismatch between them is usually silent: a prefix that isn't an option
of the script, a boolean that the script parses differently from how CWL passes it, or a default
defined differently on both sides. The workflow still runs, but with a different configuration from
the one requested and recorded in its provenance. `testing/cwl_cli.py` finds such mismatches for
scripts that use `argparse` or click (or modules run with `python -m` that use `argparse`, as the
Cobrawap blocks are): it builds the command lines that a CWL runner would build, and parses them with
the script's own parser, without running the tool. Each tool (except Elephant,
which keeps its own CWL checker) has a `test/unit/test_cwl_cli.py` that uses it, e.g.,
`tools/storage/test/unit/test_cwl_cli.py`:

```python
class TestCWLFiles(cwl_cli.CWLChecks):
    tool_dir = cwl_cli.tool_dir(__file__)
    cwl_files = ["bucket_check_access.cwl", "bucket_push_file.cwl", "download_url.cwl"]
```

Copy one for a new tool, and list its CWL files. The checks are that:

- every prefix in the CWL file is an option of the script, and every option is set by the CWL file,
  except those listed in `unexposed` (see `tools/kg/test/unit/test_cwl_cli.py`);
- the positional inputs match the script's positional arguments, in order;
- a boolean input sets a flag (`store_true`, or a click flag), and only a boolean input does;
- no two inputs set the same option;
- a default defined on both sides has the same value, as the script parses it (a default in the CWL
  file is recorded in the provenance, so it is worth keeping even when the script has the same
  one), and an input that is optional in the CWL file without a default is optional in the script;
- the script accepts a job with only the required inputs;
- the value of each input reaches the script, in the right parameter;
- no input has the same identifier as an output.

Give values in `examples` for inputs whose generated values the script would reject (e.g., a
frequency with a unit). A problem that can't be fixed straight away goes in `known_problems`, with a
comment explaining it; the test fails when it is fixed, so that the list stays up to date. The
helper reads the CWL files with `ruamel.yaml`: list it in `test/unit/requirements.txt` if the image
doesn't contain it.

To run the unit tests locally against an image you've built:

```bash
docker run --rm -e PYTHONPATH=/usr/src/app:/testing -v "$PWD/tools/<tool>/test:/test:ro" \
  -e TOOL_DIR=/tool -v "$PWD/tools/<tool>:/tool:ro" -v "$PWD/testing:/testing:ro" -w /tmp \
  --entrypoint sh docker-registry.ebrains.eu/workflow-components/<tool>:<tag> \
  -c 'pip install --quiet pytest ruamel.yaml && python -m pytest -p no:cacheprovider /test/unit'
```

(Images without pip, such as nest's, need `python -m ensurepip` before installing pytest. In the
storage image, the code is in `/home/tool`, not `/usr/src/app`.)

---

## 3. Wiring the tool into CI

CI (GitLab, `.gitlab-ci.yml`) has `build` and `release` stages. Each tool has one job in the `build`
stage, defined from the shared `.image` template. Images are **content-addressed**: the job tags
each image `:src-<tree>`, where `<tree>` is the git tree hash of the tool's `image/` directory
(`git rev-parse HEAD:tools/<tool>/image`). The tag therefore names exactly the source the image was
built from, and identical source always maps to the same tag. A `:src-` tag is pushed once and
never moved, and releases resolve images only through these tags, never through `:latest` (see
[maintainers.md](maintainers.md)).

What the job does, in every pipeline:

1. If `:src-<tree>` already exists in the registry, use it; otherwise build the image locally. An
   image whose source hasn't changed is never rebuilt.
2. Run the tool's unit tests, if it has a `test/unit/` directory, inside the image with pytest
   (see §2.4).
3. Run the tool's test, if it has one, with a pinned cwltool (the official cwltool container image)
   from the tool's `test/` directory. cwltool runs the tool's container just as it does for users,
   via its `DockerRequirement`. Overrides point every `tools/<tool>/*.cwl` at the image being tested,
   and pulling is disabled, so the test can never silently run against `:latest`.
4. **On `main` only**, and only once the tests have passed: push `:src-<tree>` if it was just built,
   and point `:latest` at it. Merge-request pipelines build and test but never push.

To add a tool, add a job that extends the template:

```yaml
image_<tool>:
  extends: .image
  variables:
    IMAGE_DIR: tools/<tool>/image
    IMAGE: <tool>                         # repository under workflow-components/
    DOCKERFILE: Dockerfile                # only needed for a variant, e.g., Dockerfile_pip
    TEST_DIR: tools/<tool>/test           # omit TEST_DIR/TEST_CMD if the tool has no test (yet)
    TEST_CMD: test.cwl <inputs>.yaml           # cwltool's arguments, run from TEST_DIR
    APP_DIR: /usr/src/app                 # only if the image keeps its code elsewhere (unit tests)
```

There are no `changes:` file lists to maintain: any change under `image/` produces a new tree and
so a new image, and nothing else does. The template excludes these jobs from release pipelines
(`RELEASE_DRY_RUN` / `RELEASE`), which only read images.

---

## 4. Registering the tool in the release process

Add an entry for the recipe in `components.yaml` so it can be versioned and registered in the KG.
See [maintainers.md section 2](maintainers.md#2-the-manifest-componentsyaml) for the full field reference;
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

Example workflows live under `examples/` as CWL `Workflow`s that chain `tools/` components, each in
its own subdirectory, `examples/<example>/`, listed in [`examples/README.md`](https://gitlab.ebrains.eu/workflows/ewl/-/blob/main/examples/README.md).
[`examples/butterworth-wavelet/demonstrator_workflow.cwl`](https://gitlab.ebrains.eu/workflows/ewl/-/blob/main/examples/butterworth-wavelet/demonstrator_workflow.cwl)
is the reference.

- Reference each step's tool with a **relative `run:` path**, e.g.,
  `run: ../../tools/kg/download_KG_datafile.cwl`. The release rewrites these to the published
  component-version URLs in the copy it publishes, so the example shows users the pattern to follow;
  keep relative paths in the repository, so that running an example locally or in CI tests the
  components you're changing.
- Connect steps with `outputSource` (a step output feeds the next step's input).
- Expose an EBRAINS `token` input and thread it into any `kg`/`storage` steps, and declare it with
  the `cwltool:Secrets` hint in the workflow too, so that `--debug` logs leave it out.
- If the workflow uploads its results, add a `storage-bucket-check-access` step and feed its
  `checked_bucket_id` output to the upload step, and also to every step that has no other step
  upstream, as an input the tool doesn't declare (e.g. `wait_for_bucket_check`). Those steps then
  wait for the check, so that a missing write access fails the run before any processing, even when
  an engine runs steps in parallel.
- Provide an `inputs.yaml` alongside it (never commit a real token — see §6).

To register the example for release, add it under the `examples:` section of `components.yaml` with
`type: workflow` (no `image`). Workflow recipes carry `has_parts` referencing their component
versions, and the published example's `run:` targets point at those component versions' URLs.

---

## 6. Local build/test loop

Create a Python venv and install `cwltool` (the reference `cwl-runner`).

```bash
# run a tool's test the way CI does: cwltool runs the tool's container via its DockerRequirement
cd tools/<tool>/test
cwltool test.cwl <inputs>.yaml

# (to test a locally built image, point the CWL's dockerPull at its tag; see section 2.2)

# debug a failing run
cwltool --debug <tool>.cwl <inputs>.yaml
```

See [users.md](users.md) for running full example workflows.

---

## 7. Secrets and pre-commit

Because EBRAINS tokens appear throughout as plain workflow inputs, a `detect-secrets` pre-commit
hook guards against accidentally committing a real one. `pre-commit` installs its own copy of
`detect-secrets` for the hook, but running `detect-secrets` directly (e.g., to update the baseline)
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

- **Canonical CI is EBRAINS GitLab** (`gitlab.ebrains.eu/workflows/ewl`).
- **Merge requests** build (if their source is new) and test every tool's image, but push nothing.
  The `check_cwl_images` job checks that every tool CWL references its image as `:latest`.
- **Pushes to `main`** build any image whose source is new, test it, push it as `:src-<tree>`, and
  point `:latest` at `main`'s source. Images whose source is unchanged are reused, not rebuilt.
- **Release pipelines** (`RELEASE_DRY_RUN` / `RELEASE`) run only the `release` stage; the image jobs
  are excluded. A release needs the `main` pipeline for its commit to have finished, so that every
  image's `:src-<tree>` exists. See [maintainers.md](maintainers.md) for the release side.
