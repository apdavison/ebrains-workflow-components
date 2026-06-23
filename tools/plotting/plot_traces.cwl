#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: plot_traces_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    # TODO: build & pin the plotting image (numpy + matplotlib + neo + nixio)
    dockerPull: docker-registry.ebrains.eu/workflow-components/plotting

doc:
     - "Plot time-series traces of Neo AnalogSignals."
     - "Grid layout: one column per segment (condition), one row per distinct signal unit. Signals sharing a unit are overlaid in the same row (e.g. excitatory and inhibitory firing rates), reproducing the original SC3 traces figure without hard-coding which signals go where."
     - "Traces are coloured by signal name (exc/inh/adapt); panel titles come from segment names; y-labels are the row units."

label: plotting-plot-traces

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
    label: "Path to the output image file (format inferred from suffix, e.g. .png or .pdf)"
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
    label: "Index or slice string of segments (conditions); one column per segment (default: all)"
    default: "all"
    inputBinding:
      prefix: --segment_index
  analog_signal_index:
    type: string?
    label: "Index or slice string of AnalogSignals to plot (default: all)"
    default: "all"
    inputBinding:
      prefix: --analog_signal_index
  channel_index:
    type: string?
    label: "Index or slice string of channels to plot within each signal (default: all)"
    default: "all"
    inputBinding:
      prefix: --channel_index
  start_time:
    type: float?
    label: "Start of the displayed time window in seconds (x-axis lower limit)"
    inputBinding:
      prefix: --start_time
  stop_time:
    type: float?
    label: "End of the displayed time window in seconds (x-axis upper limit)"
    inputBinding:
      prefix: --stop_time
  title:
    type: string?
    label: "Overall figure title (optional)"
    inputBinding:
      prefix: --title

outputs:
  traces_plot:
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
s:keywords: ["visualization"]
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
