#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: welch_power_spectrum_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Estimates the power spectrum of each channel of a signal from a file that Neo can read (NIX or
  NWB) with Welch's method, using Elephant: the signal is split into overlapping segments, and the
  periodograms of the windowed segments are averaged. The scaling gives the power spectral density
  (density) or the power spectrum (spectrum). One analog signal is processed, selected by block,
  segment and signal index, optionally limited to a time window. The result is saved as a NumPy
  .npz file, with the frequencies in Hz (`frequencies`), one row per channel (`psd`), the units of
  the result (`psd_units`), and the segment and signal indices. A PDF plot shows the spectrum of
  each channel.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/spectral/elephant.spectral.welch_psd.html

label: elephant-welch-power-spectrum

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
    label: "Write a PDF plot of the power spectrum of each channel (default: true)"
    default: true
    inputBinding:
      prefix: --visualization_plots
  n_segments:
    type: int
    label: "Number of segments (default: 8). Ignored if len_segment or frequency_resolution is given"
    default: 8
    inputBinding:
      prefix: --n_segments
  len_segment:
    type: int?
    label: "Length of the segments in samples (optional). Ignored if frequency_resolution is given"
    inputBinding:
      prefix: --len_segment
  frequency_resolution:
    type: string?
    label: "Frequency resolution (optional), as a string in the form '<number> <unit>', e.g. '1 Hz'. Sets the length of the segments"
    inputBinding:
      prefix: --frequency_resolution
  overlap:
    type: float
    label: "Overlap of consecutive segments, as a fraction of their length (default: 0.5)"
    default: 0.5
    inputBinding:
      prefix: --overlap
  window:
    type: string
    label: "Window function, as a name accepted by scipy.signal.get_window (default: hann)"
    default: hann
    inputBinding:
      prefix: --window
  nfft:
    type: int?
    label: "Length of the FFT (optional). If not provided, it is the length of the segments"
    inputBinding:
      prefix: --nfft
  detrend:
    type:
      type: enum
      symbols:
        - constant
        - linear
    label: "Detrending of each segment (default: constant)"
    default: constant
    inputBinding:
      prefix: --detrend
  scaling:
    type:
      type: enum
      symbols:
        - density
        - spectrum
    label: "Compute the power spectral density (density) or the power spectrum (spectrum) (default: density)"
    default: density
    inputBinding:
      prefix: --scaling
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
  welch_power_spectrum_output_file:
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
