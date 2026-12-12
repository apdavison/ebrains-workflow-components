#!/usr/bin/env cwl-runner
cwlVersion: v1.2

##### MORPH-TOOL #####
##### Simplify   #####
class: CommandLineTool
baseCommand: ["morph-tool", "simplify"]

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/morph-tool:latest

doc: |
  Simplifies the sections of a neuron morphology, using morph-tool, by removing points that
  deviate from a straight line by less than a tolerance (epsilon), with the
  Ramer–Douglas–Peucker algorithm.

  Documentation: https://morph-tool.readthedocs.io/en/latest/index.html

label: morph-tool-simplify

# The inputs for this process.
inputs:

  epsilon:
    type: float
    label: "Epsilon"
    inputBinding:
        position: 2
        prefix: "--epsilon"

  input_file:
    type: File
    label: "Input file to simplify"
    inputBinding:
        position: 3

  output_file:
    type: string
    inputBinding:
        position: 4

outputs:
  output_morph:
    type: File
    outputBinding:
        glob: "$(inputs.output_file)"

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
