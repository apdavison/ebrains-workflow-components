#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: time_histogram_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Computes the time histogram of spike trains from a file that Neo can read (NIX, NWB, or a NEST
  spike recorder file), using Elephant: the spikes of all selected spike trains are counted in
  bins of width `bin_size` (counts), averaged over the spike trains (mean), or divided by the bin
  size as a rate in Hz (rate); with `binary`, a spike train counts at most once per bin. The spike
  trains are selected by block and segment, and by spike train index (an index, a range such as
  4:10, or all), and only the spikes between `start_time` and `stop_time` are counted; a NEST file
  requires `stop_time`. The histogram is written as one analog signal to a NIX or NWB file
  (`action`): a file with only the histogram (new), or a copy of the input file where it replaces
  all data of the block (replace) or is added to the segment (update). Update is only available
  for NIX files, and replace and update require the input file to have the same format as the
  output file. A PDF plot shows the histogram over time.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.time_histogram.html

label: elephant-time-histogram

# The inputs for this process.
inputs:
  input_file:
    type: File
    label: "A file, containing spike train data, that can be read by Neo"
    inputBinding:
      prefix: --input_file
  input_format:
    type:
      - "null"
      - type: enum
        symbols:
          - NWBIO
          - NixIO
          - NestIO
    label: "Format of the input data, as a Neo IO class name (optional; TODO: use openMINDS content-types instead?). NEST spike recorder files are detected from their header"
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
  bin_size:
    type: string
    label: "Width of the histogram bins, as a string in the form '<number> <unit>', e.g. '5 ms'"
    inputBinding:
      prefix: --bin_size
  start_time:
    type: string?
    label: "Start time of the histogram (optional), as a string in the form '<number> <unit>', e.g. '5 ms'. If not provided, it is the start time of the spike trains"
    inputBinding:
      prefix: --start_time
  stop_time:
    type: string?
    label: "Stop time of the histogram, as a string in the form '<number> <unit>', e.g. '1000 ms'. Required for NEST spike recorder files; otherwise, if not provided, it is the stop time of the spike trains"
    inputBinding:
      prefix: --stop_time
  output:
    type:
      type: enum
      symbols:
        - counts
        - mean
        - rate
    label: "Normalization of the histogram: spike count of all spike trains (counts), spike count averaged over the spike trains (mean), or mean spike count divided by the bin size, in Hz (rate) (default: counts)"
    default: counts
    inputBinding:
      prefix: --output
  binary:
    type: boolean
    label: "Count at most one spike per spike train and bin (default: false)"
    default: false
    inputBinding:
      prefix: --binary
  visualization_plots:
    type: boolean
    label: "Write a PDF plot of the histogram (default: true)"
    default: true
    inputBinding:
      prefix: --visualization_plots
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
  spike_train_index:
    type: [int, string]
    label: "Index(es) of the spike train(s) to process, e.g., 3, 'all', or '4:10' (default: all)"
    default: "all"
    inputBinding:
      prefix: --spike_train_index
  action:
    type: string
    label: "Action on how to store the results with respect to the original data: new, replace or update. 'replace' requires a NIX or NWB input file in the format of the output file, and 'update' requires NIX input and output files"
    inputBinding:
      prefix: --action

outputs:
  time_histogram_output_file:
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


s:keywords: ["data analysis", "spike train analysis"]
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
