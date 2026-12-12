#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage02_processing.scripts.roi_selection

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Selects a region of interest (ROI) by thresholding the intensity of the
  signal. The input signal must have the array annotations `x_coords` and
  `y_coords`.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage02_processing.html

label: cobrawap-processing-roi-selection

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
    label: "Path of the output image (optional). No image is saved if not provided"
    inputBinding:
      prefix: --output_img
      valueFrom: "$(runtime.outdir)/$(self)"
  intensity_threshold:
    type: float
    label: "Threshold for the mask, between 0 and 1 (default: 0.5)"
    default: 0.5
    inputBinding:
      prefix: --intensity_threshold
  crop_to_selection:
    type:
      type: enum
      symbols:
        - "True"
        - "False"
    label: "Discard the frame outside of the ROI (default: 'True'). Quote the value in the inputs file"
    default: "True"
    inputBinding:
      prefix: --crop_to_selection

outputs:
  roi_selection_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  roi_selection_output_img_file:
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
