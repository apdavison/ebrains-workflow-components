#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: hilbert_transform_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Computes the Hilbert transform of a signal from a file that Neo can read (NIX or NWB), using
  Elephant, and stores one or more signals derived from its analytic signal (`output`): the
  amplitude envelope, in the units of the input signal, the instantaneous phase, in radians, or
  the complex analytic signal itself, which is dimensionless as Elephant returns it. Each selected
  output is stored as its own signal, in the order of the selection, and named after the output
  and the input signal (e.g. "Hilbert envelope of lfp"). The signal is zero-padded before the
  Fourier transform (`padding`). One analog signal is processed, selected by block, segment and
  signal index. The results are written to a NIX or NWB file (`action`): a file with only the
  results (new), or a copy of the input file where they replace all data of the block (replace)
  or are added to the segment, after the existing signals (update). Replace accepts only one
  output, update is only available for NIX files, and replace and update require the input file
  to have the same format as the output file.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/signal_processing/elephant.signal_processing.hilbert.html

label: elephant-hilbert-transform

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
  padding:
    type: [int, string]
    label: "Zero-padding of the signal before the Fourier transform: 'nextpow' pads to the next power of 2, 'none' does not pad, and an integer is the number of samples of the padded signal (default: nextpow)"
    default: "nextpow"
    inputBinding:
      prefix: --padding
  output:
    type:
      type: array
      items: "#hilbert_output"
    label: "Signals to store, each as its own signal: the amplitude envelope, the instantaneous phase in radians, or the dimensionless complex analytic signal (default: [envelope]). The replace action accepts only one"
    default: [envelope]
    inputBinding:
      prefix: --output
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
  action:
    type: string
    label: "Action on how to store the results with respect to the original data: new, replace, or update (replace only for one output, update only for NIX files)"
    inputBinding:
      prefix: --action

outputs:
  hilbert_transform_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

requirements:
  InlineJavascriptRequirement: {}
  # cwltool cannot bind an array of an enum defined inline, so the enum of
  # the outputs is defined here and referenced by the `output` input
  SchemaDefRequirement:
    types:
      - name: hilbert_output
        type: enum
        symbols:
          - envelope
          - phase
          - analytic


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
