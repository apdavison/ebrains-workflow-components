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
    type: boolean?
    label: "Log only warnings and errors, not informational messages (default: false)"
    inputBinding:
      position: 2
      prefix: "--quiet"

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
  - class: s:Person
    s:identifier: https://orcid.org/0000-0001-9486-1458
    s:name: Alexis Arnaudon
  - class: s:Person
    s:identifier: https://orcid.org/0000-0001-6354-9947
    s:name: Adrien Berchet
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-4408-0412
    s:name: Benoît Coste
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/a1138e9b-7bfe-4593-be39-7b0e91ca72f9
    s:name: Aleksei Sanin
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-4303-1678
    s:name: Eleftherios Zisis
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
