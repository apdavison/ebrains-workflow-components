#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage04_wave_detection.scripts.plot_movie_frames

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Creates images that show the signal on the spatial grid for each time step.
  The input signal must have the array annotations `x_coords` and `y_coords`
  and the annotation `spatial_scale`.

  Runs the block script of Cobrawap without changes.

  Documentation: https://cobrawap.readthedocs.io/en/stable/stage04_wave_detection.html

label: cobrawap-wave-detection-plot-movie-frames

# The inputs for this process.
inputs:
  data:
    type: File
    label: "Input file in a format that can be read by Neo, such as NIX"
    inputBinding:
      prefix: --data
  frame_folder:
    type: string
    label: "Directory where the frames are saved (default: frames)"
    default: "frames"
    inputBinding:
      prefix: --frame_folder
  frame_name:
    type: string
    label: "Prefix of the file names of the frames (default: frame)"
    default: "frame"
    inputBinding:
      prefix: --frame_name
  frame_format:
    type: string
    label: "Image format of the frames (default: png)"
    default: "png"
    inputBinding:
      prefix: --frame_format
  frame_rate:
    type:
      - float
      - type: enum
        symbols:
          - "None"
    label: "Number of frames per second of the signal. 'None' saves a frame for each sample (default)"
    default: "None"
    inputBinding:
      prefix: --frame_rate
  colormap:
    type: string
    label: "Name of the Matplotlib color map (default: twilight)"
    default: "twilight"
    inputBinding:
      prefix: --colormap
  plot_event:
    type: string
    label: "Name of a Neo Event to plot, e.g. 'transitions'. 'None' plots no event (default)"
    default: "None"
    inputBinding:
      prefix: --plot_event
  marker_color:
    type: string
    label: "Matplotlib color of the event markers (default: k)"
    default: "k"
    inputBinding:
      prefix: --marker_color

outputs:
  plot_movie_frames_frames:
    type: Directory
    outputBinding:
      glob: "$(inputs.frame_folder)"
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
