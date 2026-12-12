#!/usr/bin/env cwl-runner
cwlVersion: v1.2

##### MORPH-TOOL #####
##### Convert    #####
class: CommandLineTool
baseCommand: ["morph-tool", "convert", "file"]

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/morph-tool:latest

doc: |
  Converts a neuron morphology file between the SWC, ASC (Neurolucida) and H5 formats, using
  morph-tool; the output format follows from the output file's extension. Options can order the
  sections as NEURON does, recentre the morphology, reduce the soma to a single point, sanitize
  the morphology, or make the soma's area in NEURON match the original's.

  Documentation: https://morph-tool.readthedocs.io/en/latest/index.html#converter

label: morph-tool-convert-file

# The inputs for this process.
inputs:

  quiet:
    type: boolean?
    label: "Log only warnings and errors, not informational messages (default: false)"
    inputBinding:
        prefix: "--quiet"
        position: 2

  nrn_order:
    type: boolean
    inputBinding:
        prefix: "--nrn-order"
        position: 2

  recenter:
    type: boolean
    inputBinding:
        prefix: "--recenter"
        position: 2

  single_point_soma:
    type: boolean
    inputBinding:
        prefix: "--single-point-soma"
        position: 2

  sanitize:
    type: boolean
    inputBinding:
        prefix: "--sanitize"
        position: 2

  ensure_NRN_area:
    type: boolean
    inputBinding:
        prefix: "--ensure-NRN-area"
        position: 2

  input_morph:
    type: File
    label: "Input File"
    inputBinding:
        position: 3

  output_morph:
    type: string
    label: "Output File"
    inputBinding:
        position: 4


outputs:

  output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_morph)"
    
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
