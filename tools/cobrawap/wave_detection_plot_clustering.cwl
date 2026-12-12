#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage04_wave_detection.scripts.plot_clustering

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Plots the waves detected by the clustering of triggers in time and space.
  The input must contain the Event `wavefronts`.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage04_wave_detection.html

label: cobrawap-wave-detection-plot-clustering

# The inputs for this process.
inputs:
  data:
    type: File
    label: "Input file in a format that can be read by Neo, such as NIX"
    inputBinding:
      prefix: --data
  output:
    type: string
    label: "Path of the output image, e.g. 'clustering.png'"
    inputBinding:
      prefix: --output
      valueFrom: "$(runtime.outdir)/$(self)"
  time_slice:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Length of the plotted time slice, in seconds. 'None' plots the whole recording (default)"
    default: "None"
    inputBinding:
      prefix: --time_slice

outputs:
  plot_clustering_output_file:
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
