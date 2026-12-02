# Example Workflows

> This page is a quickstart for the example workflows in this directory. For the general guide to
> running examples and composing your own workflows, see [../docs/users.md](../docs/users.md).

Each subfolder of this directory contains a self-contained example workflow,
consisting of a CWL workflow definition (`*.cwl`) and an `inputs.yaml` file
with the parameters for that workflow.

Available examples:

- [`butterworth-wavelet/`](butterworth-wavelet/) — download experimental data
  from an EBRAINS dataset, apply a Butterworth band-pass filter and a wavelet
  transform with Elephant, then upload the results to EBRAINS Bucket storage.
- [`ephys-feature-extraction/`](ephys-feature-extraction/) — download a current
  and a voltage trace of a single-cell recording from an EBRAINS dataset, extract
  electrophysiological features from them with BluePyEfe, then upload the features
  to EBRAINS Bucket storage.
- [`morphology-processing/`](morphology-processing/) — download a neuron
  morphology from NeuroMorpho.org, convert it to H5 and back, simplify it, compare
  the results with the original and compute its soma surface area with morph-tool,
  then upload the results to EBRAINS Bucket storage.

## Running an example

1. Ensure you have `cwl-runner` (i.e. `cwltool`) and a container management
   engine, such as Docker or Podman, installed.

2. Edit the example's `inputs.yaml` file to set the required parameters.
   In particular, you will need to provide a valid EBRAINS auth token.
   This can be obtained from various places, such as the EBRAINS Lab or the
   KG Editor app.

3. From inside the example's folder, run the workflow with `cwl-runner`:

   ```bash
   cd butterworth-wavelet
   cwl-runner --outdir results demonstrator_workflow.cwl inputs.yaml
   ```

   If using Podman:

   ```bash
   cwl-runner --podman --outdir results demonstrator_workflow.cwl inputs.yaml
   ```

   The results will be written to the directory given by `--outdir`.
   See each example's own notes for a description of its outputs.

## Requirements

- `cwl-runner` (e.g. `cwltool`)
- Docker or Podman
- Access to the EBRAINS Docker registry

## Troubleshooting

If you encounter issues:

1. Ensure your container engine is running.
2. Check the format of your `inputs.yaml` file.
3. Run with the `--debug` flag for detailed logging.
