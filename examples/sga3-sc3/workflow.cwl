#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow

label: "SGA3 Showcase 3 — mouse TVB-AdEx brain-states workflow"
doc: |
  Reimplementation of HBP SGA3 Showcase 3 (mouse TVB-AdEx) from reusable CWL
  components.

  For each value of the spike-frequency adaptation parameter b_e (the sweep),
  a mouse 512-region TVB-AdEx simulation is run, producing standardised Neo/NIX
  output (one Segment per condition). The sweep is a `scatter`; the per-condition
  results are gathered (`merge_blocks`) into a single multi-segment file, which
  then feeds two visualisation branches:

    1. plot_traces                        -> firing-rate & adaptation traces;
    2. compute_spectral_density + plot    -> power spectral densities.

  The two figures are finally pushed to an EBRAINS Collaboratory Bucket (and are
  also exposed as workflow outputs).

requirements:
  ScatterFeatureRequirement: {}
  StepInputExpressionRequirement: {}
  MultipleInputFeatureRequirement: {}

inputs:
  b_e:
    type: float[]
    label: "Adaptation values to sweep (one simulation per value), in pA"
  run_sim:
    type: float
    label: "Total simulation length in ms"
  seed:
    type: int?
    label: "Random seed"
  variables:
    type: string?
    label: "Comma-separated model variables to export (default: E,I,W_e,W_i)"
  start_time:
    type: float?
    label: "Start of the displayed time window for traces, in seconds"
  stop_time:
    type: float?
    label: "End of the displayed time window for traces, in seconds"
  psd_method:
    type:
      - "null"
      - type: enum
        symbols: [welch, periodogram]
    label: "PSD estimator (welch = production; periodogram = SC3-compatible)"
    default: welch
  frequency_resolution:
    type: string?
    label: "Frequency resolution for Welch PSD, e.g. '1 Hz'"
  title_traces:
    type: string?
    label: "Title for the traces figure"
  title_psd:
    type: string?
    label: "Title for the PSD figure"
  token:
    type: string
    label: "EBRAINS IAM token for uploading to the Bucket"
  bucket_id:
    type: string
    label: "ID of the bucket (collab) to which figures are uploaded"
  output_folder:
    type: string
    label: "Target folder within the Bucket"

outputs:
  merged_simulation:
    type: File
    outputSource: merge/merged_file
  spectrum:
    type: File
    outputSource: compute_psd/spectrum_file
  traces_plot:
    type: File
    outputSource: plot_traces/traces_plot
  psd_plot:
    type: File
    outputSource: plot_psd/spectral_density_plot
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

  simulate:
    run: ../../tools/models/mouse-TVB-512-AdEx/simulate.cwl
    scatter: b_e
    in:
      b_e: b_e
      run_sim: run_sim
      seed: seed
      variables: variables
      output_file:
        valueFrom: "simulation.nix"
    out: [simulation_file]

  merge:
    run: ../../tools/neo/merge_blocks.cwl
    in:
      input_files: simulate/simulation_file
      output_file:
        valueFrom: "simulation_merged.nix"
    out: [merged_file]

  plot_traces:
    run: ../../tools/plotting/plot_traces.cwl
    in:
      input_file: merge/merged_file
      output_file:
        valueFrom: "fig_traces.png"
      start_time: start_time
      stop_time: stop_time
      title: title_traces
    out: [traces_plot]

  compute_psd:
    run: ../../tools/elephant/compute_spectral_density.cwl
    in:
      input_file: merge/merged_file
      output_file:
        valueFrom: "spectra.npz"
      method: psd_method
      frequency_resolution: frequency_resolution
    out: [spectrum_file]

  plot_psd:
    run: ../../tools/plotting/plot_spectral_densities.cwl
    in:
      input_file: compute_psd/spectrum_file
      output_file:
        valueFrom: "fig_psd.png"
      title: title_psd
    out: [spectral_density_plot]

  push_bucket:
    run: ../../tools/storage/bucket_push_file.cwl
    in:
      token: token
      bucket_id: bucket_id
      target_folder: output_folder
      files:
        source: [plot_traces/traces_plot, plot_psd/spectral_density_plot]
        linkMerge: merge_flattened
    out: [remote_files]


s:keywords: ["simulation", "visualization"]
s:author:
  - class: s:Person
    s:name: Andrew Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:version: "v0.1"
s:dateCreated: "2026-06-23"
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
