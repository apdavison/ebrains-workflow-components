# Users' guide — running examples and building workflows

This guide is for **users** who want to run the example workflows or compose their own workflows
from the library's components. To add a new component see [developers.md](developers.md); to publish
releases see [maintainers.md](maintainers.md).

---

## 1. Prerequisites

- **A CWL runner**: this guide uses `cwltool`, the reference implementation. Install it with
  `pip install cwltool` (or from conda-forge). Some installations also provide it as `cwl-runner`.
- **A container engine**: e.g., Docker or Podman. Tools run inside Docker images from the EBRAINS
  registry, so you need network access to `docker-registry.ebrains.eu`.
- **An EBRAINS account**: needed for tools that talk to EBRAINS services (the `kg` and `storage`
  tools) requiring user authentication.
- **A Collab you can write to**: every example uploads its results to the Bucket of an EBRAINS
  Collab, so your account needs the editor (or administrator) role in one. See
  [section 3](#3-running-an-example-workflow).

You don't need a copy of the [EWL source repository](https://gitlab.ebrains.eu/workflows/ewl): every
released component and example is published at a permanent URL, and a CWL runner can run it from
there.

---

## 2. Releases and component URLs

Each [release](https://gitlab.ebrains.eu/workflows/ewl/-/releases) publishes its components and
examples in the EBRAINS Data Proxy bucket `ebrains-workflows`. The
[latest release](https://gitlab.ebrains.eu/workflows/ewl/-/releases/permalink/latest) always opens the
newest one; its tag (e.g. `release-2026.12.04`) is the page's title.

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
  in that release (linked from the release page as the "release index");
- or browse all published component versions at
  `https://data-proxy.ebrains.eu/ebrains-workflows?prefix=ewl/components/`.

Use the `rgw.cscs.ch` URLs, on the object store behind the Data Proxy, not the Data Proxy's own file
URLs (`https://data-proxy.ebrains.eu/api/v1/buckets/...`): the Data Proxy rejects the `HEAD` request
cwltool uses to check that a file exists, so validation fails with "undefined reference".

---

## 3. Running an example workflow

The "Examples" table of a release's index (see [section 2](#2-releases-and-component-urls)) lists
its examples, with the URL of each one's workflow, and the README in the release's `examples/`
folder says what each one does.

Download the example's `inputs.yaml` from the release's tag folder, edit it, and run the example
from its URL. For the demonstrator workflow in release `release-2026.12.04` (use the
[latest release](https://gitlab.ebrains.eu/workflows/ewl/-/releases/permalink/latest)'s tag
instead):

```bash
BASE=https://rgw.cscs.ch/ebrains:ebrains-workflows/ewl/releases/release-2026.12.04/examples
curl -O $BASE/butterworth-wavelet/inputs.yaml
# edit inputs.yaml, then:
cwltool --outdir results $BASE/butterworth-wavelet/demonstrator_workflow.cwl inputs.yaml
```

Use Podman instead of Docker with `cwltool --podman ...`.

In `inputs.yaml`, set:

- `token`: your EBRAINS token (see [section 4](#4-the-ebrains-token));
- `bucket_id`: the Collab whose Bucket receives the results. Every example uploads its results, to
  show how a workflow saves them in EBRAINS, so your account needs the **editor** (or administrator)
  role in that Collab; the Collab's team settings show your role. If you have no such Collab, you can
  create one of your own in the [EBRAINS Collaboratory](https://wiki.ebrains.eu). The workflow
  checks that it can write to the Bucket before it starts processing, so a wrong `bucket_id` or a
  missing role fails within seconds.

Results are written to the directory given by `--outdir` (here, `results/`), and uploaded to the
`output_folder` in the Bucket. For the demonstrator, the results include the Butterworth-filter
output, the wavelet-transform output, and the wavelet spectrum PDFs (the PDFs are uploaded). See
the comments in each example's `inputs.yaml` for its parameters.

### What to expect

- **Run time.** The demonstrator takes a minute or two once its images are on your machine (74 s
  on a recent Mac with Apple Silicon). The first run also downloads them, about 1.9 GB.
- **Disk space.** The demonstrator writes about 1.8 GB to `--outdir` (the filtered signal and the
  wavelet transform), and cwltool keeps temporary copies of intermediate files while it runs, so
  allow several GB.
- **Container platform.** The component images are built for `linux/amd64`. On an `arm64` host,
  such as a Mac with Apple Silicon, they run under emulation: more slowly, and with a warning that
  the image platform doesn't match, for each step.
- **Read-only results.** cwltool writes the files that a workflow builds itself, rather than in a
  container, read-only (e.g. the morphology example's `*-summary.json`). Use `chmod u+w` to edit
  one.

Some messages look like failures but are expected in a successful run:

- `Error: no such object: "docker-registry.ebrains.eu/workflow-components/...@sha256:..."`, the first
  time each image is used: cwltool checks for a local copy before pulling the image;
- `WARNING: image platform (linux/amd64) does not match the expected platform (linux/arm64)`, on an
  `arm64` host (see above);
- `WARNING Ignored error cleaning up podman cidfile`, with Podman;
- `got content-type of 'binary/octet-stream'`, once for each file cwltool fetches from a release
  published before this was fixed;
- a "Workflow checker warning" that `wait_for_bucket_check` is not an input parameter: that input
  only makes the download steps wait for the bucket check, and isn't passed to the tool;
- warnings that `http://commonwl.org/cwltool#Secrets` is an unknown hint or an undefined reference:
  the components mark the token as a secret with a cwltool extension, so that cwltool keeps it out
  of its logs, and cwltool warns about the extension unless you run it with `--enable-ext`.

### Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `check_bucket` or `push_bucket` fails with "HTTP 403", saying the account "does not have write access" | Your account isn't an editor of the Collab named in `bucket_id` | Use a Collab in which you're an editor or administrator, or ask its administrator for the role |
| A step fails saying the token "is invalid or has expired" | The token has expired, or was pasted incompletely | Get a fresh token ([section 4](#4-the-ebrains-token)) |
| `check_bucket` fails with "HTTP 404", saying there is no such bucket | `bucket_id` isn't the name of a Collab with a Bucket | Use the last part of the Collab's URL; check that the Collab has a Bucket |
| `download_data` fails with "Can't reach the EBRAINS Knowledge Graph" | The Knowledge Graph is down or unreachable from your network | Try again later |
| Validation fails with "undefined reference" | The workflow uses a Data Proxy file URL | Use the `rgw.cscs.ch` URL ([section 2](#2-releases-and-component-urls)) |
| Every step fails at once, before running | The container engine isn't running | Start Docker or Podman (or pass `--podman`) |

For anything else, re-run with `--debug` for detailed logging, and check that your `inputs.yaml` is
well-formed.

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

Never commit or share an inputs file that contains a real token. Logs can also contain it: the
current components pass the token to their tools in a file and mark it as a secret, so cwltool
leaves it out of its logs, but other CWL runners, and the component versions in `release-2026.12.02`
and earlier, may print it. Check a log for your token before you share it, e.g. to ask for help.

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

3. **Run it** like an example: `cwltool --outdir results my_workflow.cwl my_inputs.yaml`.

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
