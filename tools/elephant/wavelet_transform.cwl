#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: wavelet_transform_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Computes the wavelet transform of a signal from a NIX or NWB file, with a Morlet wavelet, using
  Elephant, at one or more centre frequencies in Hz (a single value, or a range as
  start:stop:step, e.g. 10:30:2). One analog signal is processed, selected by block, segment and
  signal index, optionally limited to a time window. The result is saved as a NumPy .npz file,
  with a PDF plot of the wavelet spectrum, averaged over channels.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/signal_processing/elephant.signal_processing.wavelet_transform.html

label: elephant-wavelet-transform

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
    label: "Path to the output file"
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
    type: int?
    label: "Index of the segment to process (default: 0)"
    default: 0
    inputBinding:
      prefix: --segment_index
  analog_signal_index:
    type: int?
    label: "Index of the analog signal to process (default: 0)"
    default: 0
    inputBinding:
      prefix: --analog_signal_index
  visualization_plots:
    type: boolean
    label: "Write a PDF plot of the wavelet spectrum averaged over channels (default: true)"
    default: true
    inputBinding:
      prefix: --visualization_plots
  frequency:
    type: string
    inputBinding:
      prefix: --frequency
    label: "Center frequency of the Morlet wavelet in Hz"
  n_cycles:
    type: float?
    label: "Size of the mother wavelet (default: 6.0)"
    default: 6.0
    inputBinding:
      prefix: --n_cycles
  sampling_frequency:
    type: float?
    label: "Sampling rate of the input data in Hz (default: 1.0). It is ignored for Neo signals, which define their sampling rate"
    default: 1.0
    inputBinding:
      prefix: --sampling_frequency
  zero_padding:
    type: boolean?
    label: "Extend the data length by padding zeros (default: true)"
    default: true
    inputBinding:
      prefix: --zero_padding
  start_time:
    type: float?
    label: "Start time of the signal slice in seconds"
    inputBinding:
      prefix: --start_time
  stop_time:
    type: float?
    label: "Stop time of the signal slice in seconds"
    inputBinding:
      prefix: --stop_time

outputs:
  wavelet_transform_output_file:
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
    s:identifier: https://orcid.org/0000-0001-7292-1982
    s:name: Moritz Kern
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-0503-5264
    s:name: Cristiano Köhler
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
