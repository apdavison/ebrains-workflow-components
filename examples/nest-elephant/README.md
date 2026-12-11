# NEST simulation and spike interval statistics

## Description

This workflow simulates random balanced networks (Brunel, 2000), with
different levels of regularity in the spiking activity, and analyzes the
variability of the interspike intervals (ISIs) of their excitatory neurons.
The networks were designed with the GUI tool NEST Desktop, which provides the
definitions as a JSON project file. This file is input to the NEST component,
which runs the simulation. The NEST spike recorders save the spike times as
ASCII files, and the spike recorder file of the excitatory neurons is input to
the Elephant spike interval statistics component. The histograms of the
ISI variability measures are uploaded to an EBRAINS Bucket.

Two networks are provided, each with its inputs file:

- `brunel_network_regular.json` (`inputs_brunel_regular.yaml`): a network
  with regular spiking, with CVs of the ISIs around 0.1;
- `brunel_network_irregular.json` (`inputs_brunel_irregular.yaml`): a
  network with irregular spiking, with CVs of the ISIs around 0.6.

## Running

1. Ensure you have `cwl-runner` (i.e. `cwltool`) and a container management
   engine, such as Docker or Podman, installed.

2. The `inputs_brunel_*.yaml` files hold the parameters for the simulation
   and analysis of one network. You can modify them to pass a different NEST
   Desktop project file, simulation time, spike recorder file, ISI variability
   measures (`cv`, `cv2`, `lv`, `lvr`) or time window. Before running, set
   in each file:

   - `token`: a valid EBRAINS token, from the EBRAINS Lab or the KG Editor
     (see the users' guide);
   - `bucket_id`: the bucket of a Collab in which you have the editor (or
     administrator) role. The workflow checks that it can upload there before
     it starts the simulation;
   - `output_folder`: the folder within the bucket, `results/brunel_[name]`
     by default.

3. From inside this folder, run the workflow for each inputs file:

   ```bash
   cwl-runner --outdir ./outputs/brunel_[name] nest_elephant_workflow.cwl inputs_brunel_[name].yaml
   ```

   If using Podman:

   ```bash
   cwl-runner --podman --outdir ./outputs/brunel_[name] nest_elephant_workflow.cwl inputs_brunel_[name].yaml
   ```

   In the commands, `[name]` is either `regular` or `irregular`.

4. The workflow writes the following files to the directory given by
   `--outdir`:
    - `spike_recorder-2502-0.dat`: the spike times of the excitatory neurons;
    - `spike_recorder-2503-0.dat`: the spike times of the inhibitory neurons;
    - `isi_statistics_excitatory.npz`: one array per measure, with one value
      per excitatory neuron that spiked, and the indices of their spike trains;
    - `spike_interval_statistics_<measure>.pdf`: the histogram of each measure
      over the excitatory neurons.

   A neuron with fewer than two ISIs has NaN for every measure, and is not
   counted in the histograms.

5. The workflow uploads the `spike_interval_statistics_<measure>.pdf` files to
   `output_folder` in the bucket.
