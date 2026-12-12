#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage03_trigger_detection.scripts.calc_thresholds_fixed

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Sets the threshold between Up and Down states to a fixed value for all
  channels.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage03_trigger_detection.html

label: cobrawap-trigger-detection-calc-thresholds-fixed

# The inputs for this process.
inputs:
  data:
    type: File
    label: "Input file in a format that can be read by Neo, such as NIX"
    inputBinding:
      prefix: --data
  output:
    type: string
    label: "Path of the output NumPy array with the thresholds, e.g. 'thresholds.npy'"
    inputBinding:
      prefix: --output
  threshold:
    type: float
    label: "Value of the threshold"
    inputBinding:
      prefix: --threshold

outputs:
  calc_thresholds_fixed_output_file:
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
