#!/usr/bin/env cwl-runner
cwlVersion: v1.2

##### MORPH-TOOL #####
##### Diff       #####
class: CommandLineTool
baseCommand: ["morph-tool", "diff"]

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/morph-tool:latest

requirements:
  InlineJavascriptRequirement: {}

# morph-tool diff exits with 1 when the morphologies differ: that is an answer, not a failure
successCodes: [0, 1]

doc: |
  Compares two neuron morphology files, using morph-tool, within given relative and absolute
  tolerances. It outputs whether the morphologies are the same (`identical`), and describes how
  they differ on standard error. It fails only if morph-tool itself fails, e.g. on a file it
  can't read.

  Documentation: https://morph-tool.readthedocs.io/en/latest/#morphology-diffing

label: morph-tool-diff

# The inputs for this process.
inputs:

  rtol:
    type: float
    label: "relative tolerance"
    inputBinding:
      position: 3
      prefix: "--rtol"
  
  atol:
    type: float
    label: "absolute tolerance"
    inputBinding:
      position: 4
      prefix: "--atol"

  input_file_morph1:
    type: File
    label: "First input morph file to compare with file2."
    inputBinding:
      position: 6
  input_file_morph2:
    type: File
    label: "Second input morph file to compare with file1."
    inputBinding:
      position: 7
      
outputs:
  identical:
    type: boolean
    label: "Whether the two morphologies are the same, within the tolerances"
    outputBinding:
      # morph-tool also exits with 1 if it fails (e.g. an unreadable file), so a difference is only
      # reported if morph-tool says so; anything else fails the step
      glob: stderr.txt
      loadContents: true
      outputEval: |
        ${
          if (runtime.exitCode == 0) { return true; }
          if (self[0].contents.indexOf("Morphologies not identical") >= 0) { return false; }
          throw "morph-tool diff failed: " + self[0].contents.slice(-1000);
        }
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
