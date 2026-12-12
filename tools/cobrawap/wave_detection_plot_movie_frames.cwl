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

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage04_wave_detection.html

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
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
