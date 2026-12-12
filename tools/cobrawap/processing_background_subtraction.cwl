#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage02_processing.scripts.background_subtraction

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Subtracts the background of a signal, computed as the mean of each channel.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage02_processing.html

label: cobrawap-processing-background-subtraction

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
  output_img:
    type: string?
    label: "Path of the output image with the background (optional). No image is saved if not provided. Needs the array annotations x_coords and y_coords"
    inputBinding:
      prefix: --output_img
      valueFrom: "$(runtime.outdir)/$(self)"
  output_array:
    type: string?
    label: "Path of the output NumPy array with the background, e.g. 'background.npy' (optional)"
    inputBinding:
      prefix: --output_array

outputs:
  background_subtraction_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  background_subtraction_output_img_file:
    type: File?
    outputBinding:
      glob: "$(inputs.output_img)"
  background_subtraction_output_array_file:
    type: File?
    outputBinding:
      glob: "$(inputs.output_array)"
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
