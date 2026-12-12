#!/usr/bin/env cwl-runner
cwlVersion: v1.2

##### MORPH-TOOL #####
##### Convert    #####
class: CommandLineTool
baseCommand: ["morph-tool", "convert", "folder"]

stdout: stdout.txt
stderr: stderr.txt

requirements:
  InlineJavascriptRequirement: {}
  # morph-tool needs the output directory to exist
  InitialWorkDirRequirement:
    listing:
      - entry: "$({class: 'Directory', basename: inputs.output_morph, listing: []})"
        writable: true

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/morph-tool:latest

doc: |
  Converts all the neuron morphology files in a directory to SWC, ASC (Neurolucida) or H5, using
  morph-tool, optionally on several cores. The options are those of morph-tool-convert-file.

  Documentation: https://morph-tool.readthedocs.io/en/latest/index.html#converter

label: morph-tool-convert-folder

# The inputs for this process.
inputs:

  output_format:
    type:
      type: enum
      symbols:
        - SWC
        - ASC
        - H5
    inputBinding:
      prefix: "--extension"
      position: 2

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

  ncores:
    type: int
    inputBinding:
        prefix: "--ncores"
        position: 2

  input_morph:
    type: Directory
    label: "Input Directory"
    inputBinding:
        position: 3

  output_morph:
    type: string
    label: "Output Directory"
    inputBinding:
        position: 4


outputs:

  output_dir:
    type: Directory
    outputBinding:
      glob: "$(inputs.output_morph)"
    
  output_stdout:
    type: stdout
  output_stderr:
    type: File
    outputBinding:
      glob: stderr.txt
      # morph-tool exits with 0 even if some morphologies couldn't be converted, leaving truncated
      # output files, so the step fails if it reports any (standard error is limited to 64 KiB
      # here, which a folder of a few hundred morphologies should stay within)
      loadContents: true
      outputEval: |
        ${
          var report = self[0].contents.match(/The following morphologies could not be converted: (.*)/);
          if (report) { throw "morph-tool could not convert " + report[1]; }
          return self[0];
        }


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
