#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage04_wave_detection.scripts.optical_flow

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Calculates the optical flow (vector field) of a signal with the Horn-
  Schunck algorithm. The result is the AnalogSignal `optical_flow`. The input
  signal must have the array annotations `x_coords` and `y_coords` and the
  annotation `spatial_scale`.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage04_wave_detection.html

label: cobrawap-wave-detection-optical-flow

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
  alpha:
    type: float
    label: "Regularization parameter (default: 0.001)"
    default: 0.001
    inputBinding:
      prefix: --alpha
  max_Niter:
    type: int
    label: "Maximum number of iterations (default: 50)"
    default: 50
    inputBinding:
      prefix: --max_Niter
  convergence_limit:
    type: float
    label: "Absolute change at which the optimization is considered converged (default: 0.01)"
    default: 0.01
    inputBinding:
      prefix: --convergence_limit
  gaussian_sigma:
    type: float[]
    label: "Sigma of the Gaussian filter in each dimension: time, y, x (default: [0, 3, 3])"
    default: [0, 3, 3]
    inputBinding:
      prefix: --gaussian_sigma
  derivative_filter:
    type:
      type: enum
      symbols:
        - simple_3x3
        - prewitt_3x3
        - scharr_3x3
        - sobel_3x3
        - sobel_5x5
        - sobel_7x7
    label: "Filter kernel used to calculate the spatial derivatives (default: scharr_3x3)"
    default: "scharr_3x3"
    inputBinding:
      prefix: --derivative_filter
  use_phases:
    type:
      type: enum
      symbols:
        - "True"
        - "False"
    label: "Use the phase of the signal instead of the amplitude (default: 'False'). Quote the value in the inputs file"
    default: "False"
    inputBinding:
      prefix: --use_phases

outputs:
  optical_flow_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
  optical_flow_output_img_file:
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
