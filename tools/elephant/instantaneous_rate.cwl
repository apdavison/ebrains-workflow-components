#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: instantaneous_rate_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/elephant:latest

doc: |
  Estimates the instantaneous firing rate of spike trains from a file that Neo can read (NIX, NWB,
  or a NEST spike recorder file), by convolving the spike trains with a kernel, using Elephant.
  The kernel is one of the Elephant kernels, with the standard deviation `kernel_sigma`, or 'auto',
  which estimates the optimal Gaussian kernel for a single spike train. The spike trains are
  selected by block and segment, and by spike train index (an index, a range such as 4:10, or all),
  optionally limited to a time window; a NEST file requires `stop_time`. The rate is estimated for
  each spike train, or averaged over the spike trains (`pool_spike_trains`). The rates are written
  as one analog signal, with one channel per spike train, to a NIX or NWB file (`action`): a file
  with only the rates (new), or a copy of the input file where they replace all data of the block
  (replace) or are added to the segment (update). Update is only available for NIX files, and
  replace and update require the input file to have the same format as the output file. A PDF plot
  shows the rate of each channel over time.

  Documentation: https://elephant.readthedocs.io/en/latest/reference/_toctree/statistics/elephant.statistics.instantaneous_rate.html

label: elephant-instantaneous-rate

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
  sampling_period:
    type: string
    label: "Time stamp resolution of the spike times, as a string in the form '<number> <unit>'"
    inputBinding:
      prefix: --sampling_period
  kernel:
    type:
      type: enum
      symbols:
        - auto
        - GaussianKernel
        - AlphaKernel
        - ExponentialKernel
        - LaplacianKernel
        - RectangularKernel
        - TriangularKernel
        - EpanechnikovLikeKernel
    label: "Kernel used to estimate the rate. 'auto' estimates the optimal Gaussian kernel and works only when a single spike train is selected. Every other kernel requires kernel_sigma"
    inputBinding:
      prefix: --kernel
  kernel_sigma:
    type: string?
    label: "Standard deviation of the kernel, as a string in the form '<number> <unit>', e.g. '10 ms'. Required unless the kernel is 'auto'"
    inputBinding:
      prefix: --kernel_sigma
  cutoff:
    type: float
    label: "This factor determines the cutoff of the probability distribution of the kernel (default: 5.0)"
    inputBinding:
      prefix: --cutoff
    default: 5.0
  start_time:
    type: string?
    label: "Start time of the spike trains (optional), as a string in the form '<number> <unit>', e.g. '5 ms'"
    inputBinding:
      prefix: --start_time
  stop_time:
    type: string?
    label: "Stop time of the spike trains (optional), as a string in the form '<number> <unit>', e.g. '5 ms'"
    inputBinding:
      prefix: --stop_time
  trim:
    type: boolean
    label: "Return only the region of complete overlap with the kernel, to account for the asymmetry of a kernel (default: false)"
    inputBinding:
      prefix: --trim
    default: false
  center_kernel:
    type: boolean
    label: "Center the kernel on each spike (default: true)"
    inputBinding:
      prefix: --center_kernel
    default: true
  border_correction:
    type: boolean
    label: "Apply a border correction to prevent underestimating the firing rates at the borders (default: false). Only available for the 'auto' and GaussianKernel kernels"
    inputBinding:
      prefix: --border_correction
    default: false
  pool_spike_trains:
    type: boolean
    label: "Calculate the firing rate averaged over the spike trains (default: false)"
    inputBinding:
      prefix: --pool_spike_trains
    default: false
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
  visualization_plots:
    type: boolean
    label: "Write a PDF plot of the rate of each channel over time (default: true)"
    default: true
    inputBinding:
      prefix: --visualization_plots

outputs:
  instantaneous_rate_output_file:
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
    s:identifier: https://orcid.org/0000-0001-7292-1982
    s:name: Moritz Kern
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-0503-5264
    s:name: Cristiano Köhler
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
