#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage05_channel_wave_characterization.scripts.spatial_derivative

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Calculates the spatial derivative of the time delays of the wave triggers
  in each channel, with a kernel convolution. The input must contain an Event
  with detected waves, by default `wavefronts`. The Event must have the array
  annotations `x_coords` and `y_coords` and the annotation `spatial_scale`.

  Runs the block script of Cobrawap without changes.

  Documentation: https://cobrawap.readthedocs.io/en/stable/stage05_channel_wave_characterization.html

label: cobrawap-channel-wave-characterization-spatial-derivative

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
  kernel:
    type:
      type: enum
      symbols:
        - simple_3x3
        - prewitt_3x3
        - scharr_3x3
        - sobel_3x3
        - sobel_5x5
        - sobel_7x7
    label: "Kernel used to calculate the derivative (default: scharr_3x3)"
    default: "scharr_3x3"
    inputBinding:
      prefix: --kernel
  event_name:
    type: string
    label: "Name of the Neo Event with the waves (default: wavefronts), e.g. 'wavefronts' or 'wavemodes'"
    default: "wavefronts"
    inputBinding:
      prefix: --event_name
  interpolate:
    type:
      type: enum
      symbols:
        - "True"
        - "False"
    label: "Interpolate the wave patterns with thin-plate splines before the derivation (default: 'False'). Quote the value in the inputs file"
    default: "False"
    inputBinding:
      prefix: --interpolate
  smoothing:
    type: float
    label: "Smoothing factor of the interpolation (default: 0)"
    default: 0
    inputBinding:
      prefix: --smoothing

outputs:
  spatial_derivative_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  spatial_derivative_output_img_file:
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
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/fad19e68-a85a-43fc-b550-15d446b28681
    s:name: Giulia De Bonis
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/d77c8624-cece-4620-b2a4-935a29b741ae
    s:name: Chiara De Luca
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-1255-7300
    s:name: Michael Denker
  - class: s:Person
    s:identifier: https://orcid.org/0000-0001-7373-5962
    s:name: Robin Gutzen
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/34cf1d31-8da2-4d87-8948-b9846d6478c9
    s:name: Cosimo Lupo
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/8f9f8f4d-2425-4b85-829d-5f1e6c6565a1
    s:name: Federico Marmoreo
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-1937-6086
    s:name: Pier Stanislao Paolucci
  - class: s:Person
    s:identifier: https://kg.ebrains.eu/api/instances/17f407c3-825f-416b-a880-e0161c0e5dd3
    s:name: Elena Pastorelli
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
