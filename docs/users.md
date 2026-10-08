# Users' guide — running examples and building workflows

This guide is for **users** who want to run the example workflows or compose their own workflows from the
library's components. To add a new component see [developers.md](developers.md); to publish releases
see [maintainers.md](maintainers.md).

---

## 1. Prerequisites

- **A CWL runner**: `cwl-runner` / `cwltool` (the reference implementation).
- **A container engine**: e.g., Docker or Podman. Tools run inside Docker images from the EBRAINS
  registry, so you need network access to `docker-registry.ebrains.eu`.
- **An EBRAINS account**: needed for tools that talk to EBRAINS services (the `kg` and `storage`
  tools) requiring user authentication.

---

## 2. Running an example workflow

Example workflows live under `examples/`, each in its own subdirectory with its CWL workflow and an
`inputs.yaml`. To run the demonstrator workflow, from its directory:

```bash
cd examples/butterworth-wavelet
cwl-runner --outdir results demonstrator_workflow.cwl inputs.yaml
```

Use Podman instead of Docker with:

```bash
cwl-runner --podman --outdir results demonstrator_workflow.cwl inputs.yaml
```

Results are written to the directory given by `--outdir` (here, `results/`). For the demonstrator
that includes the Butterworth-filter output, the wavelet-transform output, and the wavelet spectrum
PDFs. See [`examples/readme.md`](../examples/readme.md) for the list of examples, and the comments in
the demonstrator's [`inputs.yaml`](../examples/butterworth-wavelet/inputs.yaml) for its parameters.

If a run fails, re-run with `--debug` for detailed logging, and check that your container engine is
running and your `inputs.yaml` is well-formed:

```bash
cwl-runner --debug --outdir results demonstrator_workflow.cwl inputs.yaml
```

---

## 3. The EBRAINS token

Tools that read from the Knowledge Graph or write to Bucket storage (`kg`, `storage`) require an
**EBRAINS IAM bearer token**, passed as an ordinary workflow input (commonly named `token` in the
example inputs). The easiest ways to get one:

- **KG Editor** — log in at [editor.kg.ebrains.eu](https://editor.kg.ebrains.eu) with your EBRAINS
  account and choose **Copy token to clipboard** from the user menu (top right).
- **EBRAINS Lab** — in a notebook at [lab.ebrains.eu](https://lab.ebrains.eu), run
  `from clb_nb_utils import oauth; print(oauth.get_token())`.

Tokens expire, so fetch a fresh one shortly before each run. Put it in your
inputs file alongside the other workflow inputs:

```yaml
# inputs.yaml
token: <paste your token here>
```

Never commit an inputs file that contains a real token.

List of current tools requiring a token:

- The `kg` download tool uses the token (via `fairgraph`) to resolve a KG dataset UUID and file path
  to an actual downloadable file.
- The `storage` tool uses the token to upload result files to an EBRAINS Collaboratory Bucket.

---

## 4. Building your own workflow from components

A workflow is a CWL `Workflow` that chains `CommandLineTool`s. To build one from this library:

1. **Pick your components.** Browse `components.yaml` for the catalogue, and read each tool's `.cwl`
   `label`/`doc` and its `inputs`/`outputs` to see what it consumes and produces. Tools live under
   `tools/<tool>/`.

2. **Reference each tool with `run:`** and connect steps with `outputSource` — the output of one step
   becomes the input of the next. A minimal two-step sketch:

   ```yaml
   cwlVersion: v1.2
   class: Workflow

   inputs:
     input_dataset: string
     input_file: string
     token: string
     # ... filter parameters ...

   outputs:
     filtered_output_file:
       type: File
       outputSource: filter/butterworth_output_file

   steps:
     download:
       run: tools/kg/download_KG_datafile.cwl
       in:
         dataset_version_uuid: input_dataset
         datafile_path: input_file
         token: token
       out: [downloaded_data]

     filter:
       run: tools/elephant/butterworth_filter.cwl
       in:
         input_file: download/downloaded_data
         # ... other inputs ...
       out: [butterworth_output_file]
   ```

   The [demonstrator workflow](../examples/butterworth-wavelet/demonstrator_workflow.cwl) is a complete, four-step
   example (download → Butterworth filter → wavelet transform → push to Bucket).

3. **Choose source vs released CWLs.**
   - **Source CWLs** (in `tools/`) refer to their Docker image by a **mutable tag**
     (`...:latest`). They always track the latest build — convenient for development, but not a fixed
     record of what ran.
   - **Released CWLs** (published in a release bundle on the EBRAINS Data Proxy) pin their image by
     `@sha256:` digest and carry a version identity registered in the Knowledge Graph. Use these when
     you need a **reproducible, citable** workflow.

   The choice is made in each step's `run:` line. To use a source CWL, give a path relative to your
   workflow file:

   ```yaml
       download:
         run: ../tools/kg/download_KG_datafile.cwl
   ```

   To use a released CWL, download the pinned files for the release tag you want. Each release's
   bundle is published on the EBRAINS Data Proxy, browsable at
   `https://data-proxy.ebrains.eu/ebrains-workflows?prefix=ewl/releases/<tag>/`, with the same
   `tools/`/`examples/` layout as this repository, and is linked from the corresponding
   [GitLab Release](https://gitlab.ebrains.eu/workflows/components/-/releases). Keep that directory
   layout when you download (released workflows reference their components by relative path), then
   point `run:` at the pinned copy:

   ```yaml
       download:
         run: releases/<tag>/tools/kg/download_KG_datafile.cwl
   ```

   See [maintainers.md](maintainers.md) for how releases are produced.
