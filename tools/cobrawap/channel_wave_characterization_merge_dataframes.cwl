#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage05_channel_wave_characterization.scripts.merge_dataframes

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Merges tables based on the values of selected columns.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage05_channel_wave_characterization.html

label: cobrawap-channel-wave-characterization-merge-dataframes

# The inputs for this process.
inputs:
  data:
    type: File[]
    label: "Tables to merge (CSV)"
    inputBinding:
      prefix: --data
  output:
    type: string
    label: "Path of the output file with the table, e.g. 'output.csv'"
    inputBinding:
      prefix: --output
  output_img:
    type: string?
    label: "Path of the output HTML file that shows the merged table (optional)"
    inputBinding:
      prefix: --output_img
  merge_key:
    type: string[]?
    label: "Columns on which the tables are merged, e.g. ['channel_id', 'wavefronts_id'] (optional). If not provided, all the common columns are used"
    inputBinding:
      prefix: --merge_key

outputs:
  merge_dataframes_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  merge_dataframes_output_img_file:
    type: File?
    outputBinding:
      glob: "$(inputs.output_img)"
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
