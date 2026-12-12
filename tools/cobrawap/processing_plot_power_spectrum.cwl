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

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage02_processing.html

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
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
