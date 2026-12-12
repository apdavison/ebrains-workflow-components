#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage05_channel_wave_characterization.scripts.annotations

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Extracts the annotations of the Neo objects into a table that complements a
  wave characterization, with one row per wave and channel. The input must
  contain an Event with detected waves, by default `wavefronts`. The input
  signal must have the array annotations `x_coords` and `y_coords`. In this
  release, the image saved with `output_img` is an empty figure.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage05_channel_wave_characterization.html

label: cobrawap-channel-wave-characterization-annotations

# The inputs for this process.
inputs:
  data:
    type: File
    label: "Input file in a format that can be read by Neo, such as NIX"
    inputBinding:
      prefix: --data
  output:
    type: string
    label: "Path of the output file with the table, e.g. 'output.csv'"
    inputBinding:
      prefix: --output
  output_img:
    type: string?
    label: "Path of the output image (optional). No image is saved if not provided"
    inputBinding:
      prefix: --output_img
      valueFrom: "$(runtime.outdir)/$(self)"
  event_name:
    type: string
    label: "Name of the Neo Event with the waves (default: wavefronts), e.g. 'wavefronts' or 'wavemodes'"
    default: "wavefronts"
    inputBinding:
      prefix: --event_name
  ignore_keys:
    type: string[]?
    label: "Keys of the annotations that are left out of the table (optional)"
    inputBinding:
      prefix: --ignore_keys
  include_keys:
    type: string[]?
    label: "Keys of the annotations that are included in the table (optional). If provided, only these are included"
    inputBinding:
      prefix: --include_keys
  profile:
    type: string
    label: "Name of the profile written to the table. 'None' writes no name (default)"
    default: "None"
    inputBinding:
      prefix: --profile

outputs:
  annotations_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  annotations_output_img_file:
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
