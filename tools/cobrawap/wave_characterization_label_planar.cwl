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

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage05_wave_characterization.html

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
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
