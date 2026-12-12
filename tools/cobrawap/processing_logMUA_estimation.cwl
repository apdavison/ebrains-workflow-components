#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage02_processing.scripts.logMUA_estimation

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Estimates the logarithmic multi-unit activity (MUA) by averaging the power
  in a frequency range. Plots are saved only if channels are given in
  `plot_channels`.

  Runs the block script of Cobrawap without changes.

  Documentation: https://cobrawap.readthedocs.io/en/stable/stage02_processing.html

label: cobrawap-processing-logmua-estimation

# The inputs for this process.
inputs:
  data:
    type: File
    label: "Input file in a format that can be read by Neo, such as NIX"
    inputBinding:
      prefix: --data
  output:
    type: string
    label: "Path of the output file, e.g. 'output.nix'"
    inputBinding:
      prefix: --output
  img_dir:
    type: string
    label: "Directory where the plots are saved (default: logMUA_plots)"
    default: "logMUA_plots"
    inputBinding:
      prefix: --img_dir
  img_name:
    type: string
    label: "File name of the plot of channel 0. '_channel0' is replaced for other channels (default: logMUA_trace_channel0.png)"
    default: "logMUA_trace_channel0.png"
    inputBinding:
      prefix: --img_name
  highpass_frequency:
    type: float
    label: "Lower bound of the frequency band, in Hz (default: 200)"
    default: 200
    inputBinding:
      prefix: --highpass_frequency
  lowpass_frequency:
    type: float
    label: "Upper bound of the frequency band, in Hz (default: 1500)"
    default: 1500
    inputBinding:
      prefix: --lowpass_frequency
  logMUA_rate:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Rate of the signal after the transformation, in Hz. 'None' lets the script set the rate (default)"
    default: "None"
    inputBinding:
      prefix: --logMUA_rate
  psd_overlap:
    type: float
    label: "Overlap parameter of Welch's algorithm, between 0 and 1 (default: 0.5)"
    default: 0.5
    inputBinding:
      prefix: --psd_overlap
  fft_slice:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Length of the time window used for the power spectrum estimate, in seconds. 'None' lets the script set the length (default)"
    default: "None"
    inputBinding:
      prefix: --fft_slice
  plot_tstart:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Start time of the plot, in seconds (default: 0). 'None' starts at the beginning of the signal"
    default: 0
    inputBinding:
      prefix: --plot_tstart
  plot_tstop:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Stop time of the plot, in seconds (default: 10). 'None' stops at the end of the signal"
    default: 10
    inputBinding:
      prefix: --plot_tstop
  plot_channels:
    type: int[]?
    label: "Indices of the channels to plot (optional). No channels are plotted if not provided"
    inputBinding:
      prefix: --plot_channels

outputs:
  logMUA_estimation_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  logMUA_estimation_plots:
    type: Directory?
    outputBinding:
      glob: "$(inputs.img_dir)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

s:keywords: ["data analysis", "wave analysis"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-0503-5264
    s:name: Cristiano Köhler
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/fad19e68-a85a-43fc-b550-15d446b28681
    s:name: Giulia De Bonis
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/d77c8624-cece-4620-b2a4-935a29b741ae
    s:name: Chiara De Luca
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-1255-7300
    s:name: Michael Denker
  - class: s:Person
    s:identifier: https://orcid.org/0000-0001-7373-5962
    s:name: Robin Gutzen
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/34cf1d31-8da2-4d87-8948-b9846d6478c9
    s:name: Cosimo Lupo
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/8f9f8f4d-2425-4b85-829d-5f1e6c6565a1
    s:name: Federico Marmoreo
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-1937-6086
    s:name: Pier Stanislao Paolucci
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/17f407c3-825f-416b-a880-e0161c0e5dd3
    s:name: Elena Pastorelli
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
