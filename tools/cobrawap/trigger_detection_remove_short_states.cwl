#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage03_trigger_detection.scripts.remove_short_states

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Removes the detected triggers (state transitions) of Up and Down states
  that are shorter than a minimum duration. The input must contain the Event
  `transitions`.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage03_trigger_detection.html

label: cobrawap-trigger-detection-remove-short-states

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
  min_up_duration:
    type: float
    label: "Minimum duration of Up states, in seconds (default: 0.005)"
    default: 0.005
    inputBinding:
      prefix: --min_up_duration
  min_down_duration:
    type: float
    label: "Minimum duration of Down states, in seconds (default: 0.005)"
    default: 0.005
    inputBinding:
      prefix: --min_down_duration
  remove_down_first:
    type:
      type: enum
      symbols:
        - "True"
        - "False"
    label: "Remove short Down states before short Up states (default: 'True'). Quote the value in the inputs file"
    default: "True"
    inputBinding:
      prefix: --remove_down_first

outputs:
  remove_short_states_output_file:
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
