#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: butterworth_filter_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Filters a signal from a data file that Neo can read, with a Butterworth filter, using Elephant.
  With only a high-pass frequency it is a high-pass filter, with only a low-pass frequency a
  low-pass filter, and with both a band-pass filter (or band-stop, if the high-pass frequency is
  the higher one). One analog signal is processed, selected by block, segment and signal index.
  The filtered signal is written to a NIX or NWB file (`action`): a file with only the filtered
  signal (new), or a copy of the input file where it replaces all data of the block (replace) or
  is added to the segment, after the existing signals (update). Update is not available for NWB
  files, as Neo does not keep the order of their blocks and segments. Replace and update require
  the input file to have the same format as the output file.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/signal_processing/elephant.signal_processing.butter.html

label: elephant-butterworth-filter

# The inputs for this process.
inputs:
  input_file:
    type: File
    label: "A file, containing sampled signals, that can be read by Neo"
    inputBinding:
      prefix: --input_file
  input_format:
    type: string?
    label: "Format of the input data, as a Neo IO class name (optional; TODO: use openMINDS content-types instead?)"
    inputBinding:
      prefix: --input_format
  output_file:
    type: string
    label: "Path to the output file"
    inputBinding:
      prefix: --output_file
  output_format:
    type:
      - "null"
      - type: enum
        symbols:
          - NWBIO
          - NixIO
    label: "Format of the output file (optional). If not provided, will be inferred from the output file suffix"
    inputBinding:
      prefix: --output_format
  highpass_frequency:
    type: string?
    label: "High-pass cut-off frequency (optional), as a string in the form '<number> <unit>', e.g. '5 kHz'"
    inputBinding:
      prefix: --highpass_frequency
  lowpass_frequency:
    type: string?
    label: "Low-pass cut-off frequency (optional), as a string in the form '<number> <unit>', e.g. '500 Hz'"
    inputBinding:
      prefix: --lowpass_frequency
  order:
    type: int
    label: "Order of the Butterworth filter. Typical value: 4"
    inputBinding:
      prefix: --order
  filter_function:
    type:
      type: enum
      symbols:
        - filtfilt
        - lfilter
        - sosfiltfilt
    inputBinding:
      prefix: --filter_function
    label: "Filter function used"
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
  action:
    type: string
    label: "Action on how to store the results with respect to the original data: new, replace, or update (update only for NIX files)"
    inputBinding:
      prefix: --action
outputs:
  butterworth_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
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