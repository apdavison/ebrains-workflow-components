#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage03_trigger_detection.scripts.hilbert_phase

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Detects trigger times (state transitions or onsets of local wavefronts) as
  the crossings of a phase value in the signal of each channel. The result is
  the Event `transitions`. Plots are saved only if channels are given in
  `plot_channels`.

  Runs the block script of Cobrawap without changes.

  Documentation: https://cobrawap.readthedocs.io/en/stable/stage03_trigger_detection.html

label: cobrawap-trigger-detection-hilbert-phase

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
    label: "Directory where the plots are saved (default: hilbert_phase_plots)"
    default: "hilbert_phase_plots"
    inputBinding:
      prefix: --img_dir
  img_name:
    type: string
    label: "File name of the plot of channel 0. '_channel0' is replaced for other channels (default: hilbert_phase_channel0.png)"
    default: "hilbert_phase_channel0.png"
    inputBinding:
      prefix: --img_name
  transition_phase:
    type: float
    label: "Phase used as threshold for the upward transition, in radians (default: -1.570796)"
    default: -1.570796
    inputBinding:
      prefix: --transition_phase
  plot_channels:
    type:
      - type: array
        items: int
      - type: enum
        symbols:
          - "None"
    label: "Indices of the channels to plot. 'None' plots no channels (default)"
    default: "None"
    inputBinding:
      prefix: --plot_channels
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

outputs:
  hilbert_phase_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  hilbert_phase_plots:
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
