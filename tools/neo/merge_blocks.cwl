#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: merge_blocks_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    # TODO: build & pin the neo-utils image (neo + nixio)
    dockerPull: docker-registry.ebrains.eu/workflow-components/neo

doc:
     - "Merge several single-segment Neo (NIX) files into one multi-segment Neo file."
     - "Gather companion to a workflow-level scatter: concatenates the Segments (in input order) into one Block, preserving segment names and annotations, so downstream components see one Segment per condition."

label: neo-merge-blocks

inputs:
  input_files:
    type: File[]
    label: "Neo (NIX) files to merge, in the desired segment order"
    inputBinding:
      prefix: --input_files
  output_file:
    type: string
    label: "Path to the merged output NIX file"
    inputBinding:
      prefix: --output_file

outputs:
  merged_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

requirements:
  InlineJavascriptRequirement: {}


s:identifier: TODO  # register a KG instance for this component
s:keywords: ["data processing"]
s:author:
  - class: s:Person
    s:name: Andrew Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:version: "v0.1"
s:dateCreated: "2026-06-23"
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
