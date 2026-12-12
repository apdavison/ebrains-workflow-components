#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: mean_firing_rate_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Computes the mean firing rate of spike trains from a file that Neo can read (NIX, NWB, or a
  NEST spike recorder file), using Elephant: the number of spikes between `start_time` and
  `stop_time` divided by the duration of that window, which is the duration of each spike train
  if no window is given. The spike trains are selected by block and segment, and by spike train
  index (an index, a range such as 4:10, or all); a NEST file requires `stop_time`. The rates are
  saved in Hz as a NumPy .npz file, with one value per spike train (`mean_firing_rate`), the
  indices of the selected spike trains, and the segment index.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.mean_firing_rate.html

label: elephant-mean-firing-rate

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
    label: "Path to the output .npz file"
    inputBinding:
      prefix: --output_file
  start_time:
    type: string?
    label: "Start time of the interval in which the rate is computed (optional), as a string in the form '<number> <unit>', e.g. '5 ms'. If not provided, it is the start time of each spike train"
    inputBinding:
      prefix: --start_time
  stop_time:
    type: string?
    label: "Stop time of the interval in which the rate is computed, as a string in the form '<number> <unit>', e.g. '1000 ms'. Required for NEST spike recorder files; otherwise, if not provided, it is the stop time of each spike train"
    inputBinding:
      prefix: --stop_time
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

outputs:
  mean_firing_rate_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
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
