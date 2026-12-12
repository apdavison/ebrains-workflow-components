#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage02_processing.scripts.plot_power_spectrum

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Plots the power spectral density of each channel and their average.

  Runs the block script of Cobrawap without changes.

  Documentation: https://cobrawap.readthedocs.io/en/stable/stage02_processing.html

label: cobrawap-processing-plot-power-spectrum

# The inputs for this process.
inputs:
  data:
    type: File
    label: "Input file in a format that can be read by Neo, such as NIX"
    inputBinding:
      prefix: --data
  output:
    type: string
    label: "Path of the output image, e.g. 'power_spectrum.png'"
    inputBinding:
      prefix: --output
      valueFrom: "$(runtime.outdir)/$(self)"
  highpass_frequency:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Lower bound of the frequency band marked in the plot, in Hz. 'None' marks no bound (default)"
    default: "None"
    inputBinding:
      prefix: --highpass_frequency
  lowpass_frequency:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Upper bound of the frequency band marked in the plot, in Hz. 'None' marks no bound (default)"
    default: "None"
    inputBinding:
      prefix: --lowpass_frequency
  psd_frequency_resolution:
    type: float
    label: "Frequency resolution of the power spectrum, in Hz (default: 5)"
    default: 5
    inputBinding:
      prefix: --psd_frequency_resolution
  psd_overlap:
    type: float
    label: "Overlap parameter of Welch's algorithm, between 0 and 1 (default: 0.5)"
    default: 0.5
    inputBinding:
      prefix: --psd_overlap

outputs:
  plot_power_spectrum_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

s:keywords: ["visualization", "wave analysis"]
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
