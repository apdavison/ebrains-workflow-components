#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: compute_spectral_density_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant@sha256:319c262d91f1a8d0ea1b9be70f6c705f85d9d61828d486d91de1fbf784d5cf36

doc:
     - "Compute power spectral densities (PSDs) of Neo AnalogSignals."
     - "For each selected (segment, AnalogSignal) pair, the per-channel PSD is computed and written to a .npz spectrum file (see the CLI docstring for the format)."
     - "method=welch uses elephant.spectral.welch_psd; method=periodogram reproduces the original Showcase 3 |FFT|^2 computation for validation."
     - "Rendering is handled separately by the plotting/plot_spectral_densities component."

label: elephant-compute-spectral-density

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
          - NixIO
          - NWBIO
    label: "Format of the input data, as a Neo IO class name (optional; inferred if omitted)"
    inputBinding:
      prefix: --input_format
  output_file:
    type: string
    label: "Path to the output .npz spectrum file"
    inputBinding:
      prefix: --output_file
  block_index:
    type: int?
    label: "Index of the block to process (default: 0)"
    default: 0
    inputBinding:
      prefix: --block_index
  block_name:
    type: string?
    label: "Name of the block to process (optional)"
    inputBinding:
      prefix: --block_name
  segment_index:
    type: string?
    label: "Index or slice string of segments to process (default: all)"
    default: "all"
    inputBinding:
      prefix: --segment_index
  analog_signal_index:
    type: string?
    label: "Index or slice string of AnalogSignals to process per segment (default: all)"
    default: "all"
    inputBinding:
      prefix: --analog_signal_index
  method:
    type:
      - "null"
      - type: enum
        symbols:
          - welch
          - periodogram
    label: "PSD estimator: 'welch' (production) or 'periodogram' (SC3-compatible validation)"
    inputBinding:
      prefix: --method
  frequency_resolution:
    type: string?
    label: "Frequency resolution for Welch PSD as '<number> <unit>', e.g. '1 Hz'"
    inputBinding:
      prefix: --frequency_resolution

outputs:
  spectrum_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

requirements:
  InlineJavascriptRequirement: {}


s:identifier: TODO  # register a KG instance for this component
s:keywords: ["data analysis"]
s:author:
  - class: s:Person
    s:name: Andrew Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:version: "v0.1"
s:dateCreated: "2026-06-21"
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
