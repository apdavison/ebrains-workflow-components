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
- [`nest-elephant/`](nest-elephant/) — simulate random balanced networks with
  NEST, from NEST Desktop project files, compute the variability of the
  interspike intervals of the excitatory neurons with Elephant, then upload the
  histograms to EBRAINS Bucket storage. A more detailed
  description of this example is in [`nest-elephant/README.md`](nest-elephant/README.md).

## Running an example

1. Install `cwltool` (`pip install cwltool`) and a container engine, such as
   Docker or Podman.

2. Edit the example's `inputs.yaml` file to set the required parameters:

   - `token`: a valid EBRAINS token, from the EBRAINS Lab or the KG Editor
     (see the users' guide);
   - `bucket_id`: the bucket of a Collab in which you have the editor (or
     administrator) role. Every example uploads its results there, and checks
     that it can before it starts processing.

3. From inside the example's folder, run the workflow with `cwltool`:

   ```bash
   cd butterworth-wavelet
   cwltool --outdir results demonstrator_workflow.cwl inputs.yaml
   ```

   If using Podman:

   ```bash
   cwltool --podman --outdir results demonstrator_workflow.cwl inputs.yaml
   ```

   The results will be written to the directory given by `--outdir`, and
   uploaded to the bucket. See each example's own notes for a description of
   its outputs.

## Requirements

- `cwltool` (or another CWL runner)
- Docker or Podman
- Access to the EBRAINS Docker registry
- An EBRAINS account with the editor role in a Collab

## Troubleshooting

If you encounter issues:

1. Ensure your container engine is running.
2. Check the format of your `inputs.yaml` file.
3. Run with the `--debug` flag for detailed logging.

See the troubleshooting section of the users' guide for specific errors.
