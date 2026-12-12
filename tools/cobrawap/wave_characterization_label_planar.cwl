#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage05_wave_characterization.scripts.label_planar

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Calculates the planarity of each wave, and plots each wave. The input must
  contain the AnalogSignal `optical_flow`. The input must contain an Event
  with detected waves, by default `wavefronts`. In this release, the image
  saved with `output_img` is an empty figure. The plots of the waves are not
  affected.

  Runs the block script of Cobrawap without changes.

  Documentation: https://cobrawap.readthedocs.io/en/stable/stage05_wave_characterization.html

label: cobrawap-wave-characterization-label-planar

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
      valueFrom: "$(runtime.outdir)/$(self)"
  output_img:
    type: string?
    label: "Path of the output image (optional). No image is saved if not provided"
    inputBinding:
      prefix: --output_img
      valueFrom: "$(runtime.outdir)/$(self)"
  alignment_threshold:
    type: float
    label: "Threshold for the alignment of the velocity vectors at the transitions (default: 0.85)"
    default: 0.85
    inputBinding:
      prefix: --alignment_threshold
  event_name:
    type: string
    label: "Name of the Neo Event with the waves (default: wavefronts), e.g. 'wavefronts' or 'wavemodes'"
    default: "wavefronts"
    inputBinding:
      prefix: --event_name

outputs:
  label_planar_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  label_planar_output_img_file:
    type: File?
    outputBinding:
      glob: "$(inputs.output_img)"
  label_planar_wave_plots:
    type: File[]
    outputBinding:
      glob: "wave_*.png"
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
