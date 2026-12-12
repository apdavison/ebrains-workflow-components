#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: multitaper_power_spectrum_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Estimates the power spectral density of each channel of a signal from a file that Neo can read
  (NIX or NWB) with the multitaper method, using Elephant: the periodograms of the signal tapered
  with orthogonal Slepian sequences are averaged. One analog signal is processed, selected by
  block, segment and signal index, optionally limited to a time window. The result is saved as a
  NumPy .npz file, with the frequencies in Hz (`frequencies`), one row per channel (`psd`), the
  units of the PSD (`psd_units`), and the segment and signal indices. A PDF plot shows the power
  spectral density of each channel.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/spectral/elephant.spectral.multitaper_psd.html

label: elephant-multitaper-power-spectrum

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
    label: "Write a PDF plot of the power spectral density of each channel (default: true)"
    default: true
    inputBinding:
      prefix: --visualization_plots
  nw:
    type: float
    label: "Time-halfbandwidth product, which sets the number of tapers if num_tapers is not given (default: 4.0). Ignored if peak_resolution is given"
    default: 4.0
    inputBinding:
      prefix: --nw
  num_tapers:
    type: int?
    label: "Number of tapers (optional). Ignored if peak_resolution is given"
    inputBinding:
      prefix: --num_tapers
  peak_resolution:
    type: string?
    label: "Spectral resolution (optional), as a string in the form '<number> <unit>', e.g. '2 Hz'. Sets nw and the number of tapers"
    inputBinding:
      prefix: --peak_resolution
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
  multitaper_power_spectrum_output_file:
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
