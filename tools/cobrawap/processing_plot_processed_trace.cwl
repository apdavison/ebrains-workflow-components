#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage02_processing.scripts.plot_processed_trace

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Plots signal traces before and after the application of processing steps.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage02_processing.html

label: cobrawap-processing-plot-processed-trace

# The inputs for this process.
inputs:
  original_data:
    type: File
    label: "File with the original signal, in a format that can be read by Neo"
    inputBinding:
      prefix: --original_data
  data:
    type: File
    label: "File with the processed signal, in a format that can be read by Neo"
    inputBinding:
      prefix: --data
  img_dir:
    type: string
    label: "Directory where the plots are saved (default: processed_trace_plots)"
    default: "processed_trace_plots"
    inputBinding:
      prefix: --img_dir
  img_name:
    type: string
    label: "File name of the plot of channel 0. '_channel0' is replaced for other channels (default: processed_trace_channel0.png)"
    default: "processed_trace_channel0.png"
    inputBinding:
      prefix: --img_name
  t_start:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Start time of the plot, in seconds (default: 0). 'None' starts at the beginning of the signal"
    default: 0
    inputBinding:
      prefix: --t_start
  t_stop:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Stop time of the plot, in seconds (default: 10). 'None' stops at the end of the signal"
    default: 10
    inputBinding:
      prefix: --t_stop
  channels:
    type: int[]
    label: "Indices of the channels to plot"
    inputBinding:
      prefix: --channels

outputs:
  plot_processed_trace_plots:
    type: Directory
    outputBinding:
      glob: "$(inputs.img_dir)"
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
