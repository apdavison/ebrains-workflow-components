#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage02_processing.scripts.frequency_filter

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Filters a signal between a high-pass and a low-pass frequency with a
  Butterworth filter. Both frequencies are required.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage02_processing.html

label: cobrawap-processing-frequency-filter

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
  highpass_frequency:
    type: float
    label: "Lower bound of the frequency band, in Hz"
    inputBinding:
      prefix: --highpass_frequency
  lowpass_frequency:
    type: float
    label: "Upper bound of the frequency band, in Hz"
    inputBinding:
      prefix: --lowpass_frequency
  order:
    type: int
    label: "Order of the filter (default: 2)"
    default: 2
    inputBinding:
      prefix: --order
  filter_function:
    type:
      type: enum
      symbols:
        - filtfilt
        - lfilter
        - sosfiltfilt
    label: "Filter function used (default: filtfilt)"
    default: "filtfilt"
    inputBinding:
      prefix: --filter_function

outputs:
  frequency_filter_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

s:keywords: ["data analysis", "wave analysis"]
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
