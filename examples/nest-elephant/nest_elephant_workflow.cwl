#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow
# keeps the token out of cwltool's logs, including --debug output; other runners ignore this hint
hints:
  cwltool:Secrets:
    secrets: [token]

label: NEST simulation and spike interval statistics
doc: |
  This workflow simulates a spiking neural network with NEST, computes the variability of the
  interspike intervals (ISIs) of the excitatory neurons with Elephant, then uploads the
  histograms of the measures to EBRAINS Bucket storage.

  The steps are:

  1. simulate the network defined by a NEST Desktop project file, which writes the spike times
     of each spike recorder to an ASCII file;
  2. select the spike recorder file of the excitatory neurons by its name;
  3. compute the ISI variability measures of every excitatory neuron that spiked, between the
     start and stop times, with a histogram of each measure over the neurons;
  4. upload the histograms to the bucket.

inputs:
  network_file:
    type: File
    label: "A JSON file containing the definition of the network and kernel. This can be obtained by designing the network with the NEST Desktop GUI and exporting the project"
  output_dir_path:
    type: string
    label: "Path to the folder where NEST simulation output files are saved"
  simulation_time:
    type: float?
    label: "Simulation time in milliseconds. If not defined, it will be read from the JSON file."
  spike_filename:
    type: string
    label: "Filename of the spike recorder output to use"
  statistics_output_filename:
    type: string
    label: "Name of the .npz file with the ISI variability measures"
  # The component types the measures with an enum that only its own document
  # defines, so this input is checked against that enum when the step runs
  measures:
    type: Any
    label: "List of the ISI variability measures to compute, of cv, cv2, lv and lvr"
  start_time:
    type: string
    label: "Start time of the spike trains, as a string in the form '<number> <unit>'"
  stop_time:
    type: string
    label: "Stop time of the spike trains, as a string in the form '<number> <unit>'"
  token:
    type: string
    label: "EBRAINS IAM token for uploading to Bucket"
  output_folder:
    type: string
    label: "Output folder within Bucket"
  bucket_id:
    type: string
    label: ID of the bucket (collab) to which outputs should be uploaded

outputs:
  simulation_output:
    type: Directory
    outputSource: step_nest_simulation/output_dir
  statistics_output_file:
    type: File
    outputSource: step_spike_interval_statistics/spike_interval_statistics_output_file
  visualization_plots_pdf:
    type: File[]
    outputSource: step_spike_interval_statistics/visualization_plots_pdf
  remote_files:
    type:
      type: array
      items:
        type: record
        fields:
          location: string
          basename: string?
          checksum: string?
          size: long?
          format: string?
    outputSource: push_bucket/remote_files

steps:
  # the simulation waits for this check, so that a wrong bucket or missing write access fails
  # the run before any processing, even when an engine runs steps in parallel
  check_bucket:
    run: ../../tools/storage/bucket_check_access.cwl
    in:
      token: token
      bucket_id: bucket_id
      target_folder: output_folder
    out: [checked_bucket_id]

  step_nest_simulation:
    run: ../../tools/nest/nest_simulation.cwl
    in:
      # not passed to the tool: makes this step wait for the bucket check
      wait_for_bucket_check: check_bucket/checked_bucket_id
      network_file: network_file
      output_dir_path: output_dir_path
      simulation_time: simulation_time
    out: [output_dir]

  step_get_excitatory_spike_file:
    run:
      class: ExpressionTool
      cwlVersion: v1.2
      inputs:
        output_dir: Directory
        spike_filename: string
      outputs:
        network_excitatory_spikes:
          type: File
      # ES5.1, the version the CWL standard specifies for expressions
      expression: |
        ${
          var listing = inputs.output_dir.listing;
          for (var i = 0; i < listing.length; i++) {
            if (listing[i].basename === inputs.spike_filename) {
              return {network_excitatory_spikes: listing[i]};
            }
          }
          var names = listing.map(function (f) { return f.basename; });
          throw "No file named '" + inputs.spike_filename + "' in the NEST output directory, which contains: " + names.join(", ");
        }
    in:
      output_dir: step_nest_simulation/output_dir
      spike_filename: spike_filename
    out: [network_excitatory_spikes]

  step_spike_interval_statistics:
    run: ../../tools/elephant/spike_interval_statistics.cwl
    in:
      input_file: step_get_excitatory_spike_file/network_excitatory_spikes
      input_format:
        default: "NestIO"
      output_file: statistics_output_filename
      measures: measures
      start_time: start_time
      stop_time: stop_time
    out: [spike_interval_statistics_output_file, visualization_plots_pdf]

  push_bucket:
    run: ../../tools/storage/bucket_push_file.cwl
    in:
      token: token
      bucket_id: check_bucket/checked_bucket_id
      target_folder: output_folder
      files: step_spike_interval_statistics/visualization_plots_pdf
    out: [remote_files]

requirements:
  InlineJavascriptRequirement: {}
  LoadListingRequirement:
    loadListing: deep_listing

s:keywords: ["spike train analysis", "simulation"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-0503-5264
    s:name: Cristiano Köhler
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/
 cwltool: http://commonwl.org/cwltool#

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
