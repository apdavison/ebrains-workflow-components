#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage04_wave_detection.scripts.plot_waves

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Plots snapshots of the signal that show the detected waves. The input must
  contain the AnalogSignal `optical_flow` and the Event `wavefronts`.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage04_wave_detection.html

label: cobrawap-wave-detection-plot-waves

# The inputs for this process.
inputs:
  data:
    type: File
    label: "Input file in a format that can be read by Neo, such as NIX"
    inputBinding:
      prefix: --data
  output_dir:
    type: string
    label: "Directory where the plots are saved (default: wave_plots)"
    default: "wave_plots"
    inputBinding:
      prefix: --output_dir
  img_name:
    type: string
    label: "File name of the plot of wave 0. 'id0' is replaced for other waves (default: wave_id0.png)"
    default: "wave_id0.png"
    inputBinding:
      prefix: --img_name
  time_window:
    type: float
    label: "Size of the plotted time window, in seconds (default: 0.4)"
    default: 0.4
    inputBinding:
      prefix: --time_window
  colormap:
    type: string
    label: "Name of the Matplotlib color map (default: viridis)"
    default: "viridis"
    inputBinding:
      prefix: --colormap

outputs:
  plot_waves_plots:
    type: Directory?
    outputBinding:
      glob: "$(inputs.output_dir)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

s:keywords: ["visualization", "wave analysis"]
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
