# Users' guide — running examples and building workflows

This guide is for **users** who want to run the example workflows or compose their own workflows
from the library's components. To add a new component see [developers.md](developers.md); to publish
releases see [maintainers.md](maintainers.md).

---

## 1. Prerequisites

- **A CWL runner**: `cwl-runner` / `cwltool` (the reference implementation).
- **A container engine**: e.g., Docker or Podman. Tools run inside Docker images from the EBRAINS
  registry, so you need network access to `docker-registry.ebrains.eu`.
- **An EBRAINS account**: needed for tools that talk to EBRAINS services (the `kg` and `storage`
  tools) requiring user authentication.

You don't need a copy of the [EWL source repository](https://gitlab.ebrains.eu/workflows/ewl): every
released component and example is published at a permanent URL, and a CWL runner can run it from
there.

---

## 2. Releases and component URLs

Each [release](https://gitlab.ebrains.eu/workflows/ewl/-/releases) publishes its components and
examples in the EBRAINS Data Proxy bucket `ebrains-workflows`:

- each **component version** at a permanent URL,
  `https://rgw.cscs.ch/ebrains:ebrains-workflows/ewl/components/<component>/<version>/<file>.cwl`;
- each release's **examples**, with their `inputs.yaml`, in the release's tag folder,
  `https://rgw.cscs.ch/ebrains:ebrains-workflows/ewl/releases/<tag>/examples/`.

A released component pins its container image by `@sha256:` digest and carries a version identity
registered in the Knowledge Graph, and a published version never changes. So a workflow that uses
released components gives a **reproducible, citable** record of what ran, and runs the same anywhere.
No download or EBRAINS token is needed to fetch a released file: cwltool, and the EBRAINS workflow
runners, fetch it themselves.

To find a URL:

- each [GitLab Release](https://gitlab.ebrains.eu/workflows/ewl/-/releases) lists the versions new or
  modified in it, with their URLs;
- each release's tag folder has a `README.md` listing the URL of every component and example version
  in that release;
- or browse all published component versions at
  `https://data-proxy.ebrains.eu/ebrains-workflows?prefix=ewl/components/`.

Use the `rgw.cscs.ch` URLs, on the object store behind the Data Proxy, not the Data Proxy's own file
URLs (`https://data-proxy.ebrains.eu/api/v1/buckets/...`): the Data Proxy rejects the `HEAD` request
cwltool uses to check that a file exists, so validation fails with "undefined reference".

---

## 3. Running an example workflow

Download the example's `inputs.yaml` from the release's tag folder, edit it (see
[section 4](#4-the-ebrains-token) for the token), and run the example from its URL. For the
demonstrator workflow in release `release-2026.12.02` (use the latest release's tag instead):

```bash
BASE=https://rgw.cscs.ch/ebrains:ebrains-workflows/ewl/releases/release-2026.12.02/examples
curl -O $BASE/butterworth-wavelet/inputs.yaml
# edit inputs.yaml, then:
cwl-runner --outdir results $BASE/butterworth-wavelet/demonstrator_workflow.cwl inputs.yaml
```

Use Podman instead of Docker with `cwl-runner --podman ...`.

Results are written to the directory given by `--outdir` (here, `results/`). For the demonstrator
that includes the Butterworth-filter output, the wavelet-transform output, and the wavelet spectrum
PDFs. See the comments in each example's `inputs.yaml` for its parameters, and the
[list of examples](https://gitlab.ebrains.eu/workflows/ewl/-/blob/main/examples/README.md) for what
each one does.

If a run fails, re-run with `--debug` for detailed logging, and check that your container engine is
running and your `inputs.yaml` is well-formed.

---

## 4. The EBRAINS token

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

## 5. Building your own workflow from components

A workflow is a CWL `Workflow` that chains `CommandLineTool`s. To build one from this library:

1. **Pick your components.** Browse a release's `README.md` (see [section
   2](#2-releases-and-component-urls)) for the catalogue, and read each component's `label`/`doc`
   and its `inputs`/`outputs` to see what it consumes and produces.

2. **Reference each component by its URL with `run:`** and connect steps with `outputSource` — the
   output of one step becomes the input of the next. A minimal two-step sketch:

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
       run: https://rgw.cscs.ch/ebrains:ebrains-workflows/ewl/components/kg-download-datafile/0.4/download_KG_datafile.cwl
       in:
         dataset_version_uuid: input_dataset
         datafile_path: input_file
         token: token
       out: [downloaded_data]

     filter:
       run: https://rgw.cscs.ch/ebrains:ebrains-workflows/ewl/components/elephant-butterworth-filter/0.3/butterworth_filter.cwl
       in:
         input_file: download/downloaded_data
         # ... other inputs ...
       out: [butterworth_output_file]
   ```

   Each release's examples are published in exactly this form: copy one as the starting point for
   your own workflow. The demonstrator workflow is a complete, four-step example (download →
   Butterworth filter → wavelet transform → push to Bucket).

3. **Run it** like an example: `cwl-runner --outdir results my_workflow.cwl my_inputs.yaml`.

---

## 6. Alternative: local copies of the component CWL files

You can also copy component CWL files to your own machine, or use them from a clone of the [EWL
source repository](https://gitlab.ebrains.eu/workflows/ewl) (under `tools/`), and reference them in
`run:` by a path relative to your workflow file:

```yaml
    download:
      run: ../../tools/kg/download_KG_datafile.cwl
```

This is what the examples in the source repository do, as it's convenient when developing the
components. For your own workflows, it has downsides:

- **The source CWL files aren't pinned.** In the source repository, a component refers to its
  container image by a mutable tag (`...:latest`), so the same workflow can run different software
  from one day to the next.
- **Nothing records which version ran.** A local file has no version identity in the Knowledge Graph,
  so the provenance of your results points at a path on your machine rather than at a citable
  component version. This holds even for a local copy of a released file, which also loses its link
  to the published original if you edit it.
- **You have to keep the copies up to date yourself**, and the components on the source repository's
  `main` branch may include changes that haven't been released yet.

See [maintainers.md](maintainers.md) for how releases are produced.
