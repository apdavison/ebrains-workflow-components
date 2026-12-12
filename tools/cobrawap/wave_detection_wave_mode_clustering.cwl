#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage04_wave_detection.scripts.wave_mode_clustering

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Clusters similar waves into modes. The input must contain the Event
  `wavefronts`. The result is the Event `wavemodes`.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage04_wave_detection.html

label: cobrawap-wave-detection-wave-mode-clustering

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
  min_trigger_fraction:
    type: float
    label: "Minimum fraction of the channels that is involved in a wave (default: 0.5)"
    default: 0.5
    inputBinding:
      prefix: --min_trigger_fraction
  num_wave_neighbours:
    type: int
    label: "Number of similar waves from which missing values are extrapolated (default: 5)"
    default: 5
    inputBinding:
      prefix: --num_wave_neighbours
  wave_outlier_quantile:
    type: float
    label: "Fraction of similar waves to keep, between 0 and 1 (default: 0.95)"
    default: 0.95
    inputBinding:
      prefix: --wave_outlier_quantile
  pca_dims:
    type:
      - int
      - type: enum
        symbols:
          - "None"
    label: "Number of dimensions to which wave patterns are reduced before the clustering. 'None' does not reduce them (default)"
    default: "None"
    inputBinding:
      prefix: --pca_dims
  num_kmeans_cluster:
    type: int
    label: "Number of wave modes to cluster with k-means (default: 5)"
    default: 5
    inputBinding:
      prefix: --num_kmeans_cluster
  interpolation_step_size:
    type: float
    label: "Grid spacing of the interpolation, between 0 and 1 (default: 0.2)"
    default: 0.2
    inputBinding:
      prefix: --interpolation_step_size
  interpolation_smoothing:
    type: float
    label: "Smoothing of the interpolation: 0 is no smoothing (default: 0)"
    default: 0
    inputBinding:
      prefix: --interpolation_smoothing

outputs:
  wave_mode_clustering_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  wave_mode_clustering_output_img_file:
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
