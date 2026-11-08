#!/usr/bin/env cwl-runner
cwlVersion: v1.2

##### MORPH-TOOL #####
##### Soma-Surface  #####
class: CommandLineTool
baseCommand: ["morph-tool", "soma-surface"]

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/morph-tool:latest

doc: |
  Computes the surface area of a neuron morphology's soma as NEURON computes it, using
  morph-tool, and writes it to standard output.

  Documentation: https://morph-tool.readthedocs.io/en/stable/index.html#soma-intricacies

label: morph-tool-soma-surface

# The inputs for this process.
inputs:
  
  quiet:
    type: boolean
    label: "quiet"
    inputBinding:
      position: 2
      prefix: "--quiet"

  noquiet:
    type: boolean
    label: "no-quiet"
    inputBinding:
      position: 2
      prefix: "--no-quiet"

  input_file:
    type: File
    label: "input morph file"
    inputBinding:
      position: 3
outputs:
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr


s:keywords: ["neuron morphology"]
s:author:
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/8cd14e38-ccdc-4a0d-8e3c-772ef591b188
    s:name: Florent Bonnier
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
