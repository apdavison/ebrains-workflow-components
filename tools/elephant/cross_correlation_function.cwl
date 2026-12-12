#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: cross_correlation_function_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Computes the cross-correlation function between pairs of channels of a signal from a file that
  Neo can read (NIX or NWB), using Elephant. Optionally, the Hilbert envelope of the
  cross-correlation function is returned instead, which follows the amplitude of an oscillatory
  correlation. One analog signal is processed, selected by block, segment and signal index,
  optionally limited to a time window. The channel pairs are given as 'i,j' (e.g. ['0,1', '0,2']); without them, every pair of
  distinct channels is used. The result is saved as a NumPy .npz file, with the time lags in
  seconds (`lags`), one column per pair (`cross_correlation`), the pairs (`channel_pairs`), and the
  segment and signal indices. A PDF plot shows the cross-correlation function of each pair.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/signal_processing/elephant.signal_processing.cross_correlation_function.html

label: elephant-cross-correlation-function

# The inputs for this process.
inputs:
  input_file:
    type: File
    label: "A file, containing sampled signals, that can be read by Neo"
    inputBinding:
      prefix: --input_file
  input_format:
    type:
      - "null"
      - type: enum
        symbols:
          - NWBIO
          - NixIO
    label: "Format of the input data, as a Neo IO class name (optional; TODO: use openMINDS content-types instead?)"
    inputBinding:
      prefix: --input_format
  output_file:
    type: string
    label: "Path to the output .npz file"
    inputBinding:
      prefix: --output_file
  block_index:
    type: int?
    label: "Index of the block to process (default: 0 unless `block_name` is given)"
    inputBinding:
      prefix: --block_index
  block_name:
    type: string?
    label: "Name of the block to process (optional)"
    inputBinding:
      prefix: --block_name
  segment_index:
    type: int
    label: "Index of the segment to process (default: 0)"
    default: 0
    inputBinding:
      prefix: --segment_index
  analog_signal_index:
    type: int
    label: "Index of the analog signal to process (default: 0)"
    default: 0
    inputBinding:
      prefix: --analog_signal_index
  visualization_plots:
    type: boolean
    label: "Write a PDF plot of the cross-correlation function of each channel pair (default: true)"
    default: true
    inputBinding:
      prefix: --visualization_plots
  channel_pairs:
    type: string[]?
    label: "Pairs of channel indexes of the signal, each as 'i,j', e.g. ['0,1', '0,2'] (optional). If not provided, every pair of distinct channels is used"
    inputBinding:
      prefix: --channel_pairs
  hilbert_envelope:
    type: boolean
    label: "Return the Hilbert envelope of the cross-correlation function instead of the function itself (default: false)"
    default: false
    inputBinding:
      prefix: --hilbert_envelope
  n_lags:
    type: int?
    label: "Number of lags in each direction (optional). If not provided, the lags span the full length of the signal"
    inputBinding:
      prefix: --n_lags
  scaleopt:
    type:
      type: enum
      symbols:
        - none
        - biased
        - unbiased
        - normalized
        - coeff
    label: "Normalization of the cross-correlation function (default: unbiased)"
    default: unbiased
    inputBinding:
      prefix: --scaleopt
  start_time:
    type: string?
    label: "Start time of the signal slice (optional), as a string in the form '<number> <unit>', e.g. '500 ms'"
    inputBinding:
      prefix: --start_time
  stop_time:
    type: string?
    label: "Stop time of the signal slice (optional), as a string in the form '<number> <unit>', e.g. '2 s'"
    inputBinding:
      prefix: --stop_time

outputs:
  cross_correlation_function_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
  visualization_plots_pdf:
    type: File[]
    outputBinding:
      glob: "*.pdf"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

requirements:
  InlineJavascriptRequirement: {}


s:keywords: ["data analysis"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-0503-5264
    s:name: Cristiano Köhler
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
