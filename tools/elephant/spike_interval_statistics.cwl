#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: spike_interval_statistics_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Computes variability measures of the interspike intervals (ISIs) of spike trains from a file
  that Neo can read (NIX, NWB, or a NEST spike recorder file), using Elephant: the coefficient
  of variation (CV), CV2, the local variation (LV), and the revised local variation (LvR), with
  the refractory period `lvr_refractory_period`. The spike trains are selected by block and
  segment, and by spike train index (an index, a range such as 4:10, or all), and only the
  spikes between `start_time` and `stop_time` are measured; a NEST file requires `stop_time`.
  Each measure has one value per spike train, which is NaN for a spike train with fewer than
  two ISIs. The values are saved as a NumPy .npz file, with one array per measure, the indices
  of the selected spike trains, and the segment index. A PDF histogram of each measure over the
  spike trains is written to its own file.

  Documentation:
  https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.isi.html
  https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.cv.html
  https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.cv2.html
  https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.lv.html
  https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.lvr.html

label: elephant-spike-interval-statistics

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
  spike_train_index:
    type: [int, string]
    label: "Index(es) of the spike train(s) to process, e.g., 3, 'all', or '4:10' (default: all)"
    default: "all"
    inputBinding:
      prefix: --spike_train_index
  start_time:
    type: string?
    label: "Start time of the window of the spikes whose intervals are measured (optional; default: start of the spike trains), as a string in the form '<number> <unit>', e.g. '5 ms'"
    inputBinding:
      prefix: --start_time
  stop_time:
    type: string?
    label: "Stop time of the window of the spikes whose intervals are measured (optional; default: stop of the spike trains, required for NEST input), as a string in the form '<number> <unit>', e.g. '5 ms'"
    inputBinding:
      prefix: --stop_time
  measures:
    type:
      type: array
      items: "#isi_measure"
    label: "ISI variability measures to compute (default: cv)"
    default: [cv]
    inputBinding:
      prefix: --measures
  lvr_refractory_period:
    type: string
    label: "Refractory period R of the LvR measure, as a string in the form '<number> <unit>' (default: '5 ms')"
    default: "5 ms"
    inputBinding:
      prefix: --lvr_refractory_period
  visualization_plots:
    type: boolean
    label: "Write a PDF histogram of each measure over the spike trains, one file per measure (default: true)"
    default: true
    inputBinding:
      prefix: --visualization_plots

outputs:
  spike_interval_statistics_output_file:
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
  # cwltool cannot bind an array of an enum defined inline, so the enum of
  # the measures is defined here and referenced by the `measures` input
  SchemaDefRequirement:
    types:
      - name: isi_measure
        type: enum
        symbols:
          - cv
          - cv2
          - lv
          - lvr


s:keywords: ["data analysis", "spike train analysis"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-0503-5264
    s:name: Cristiano Köhler
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
