#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand:
  - python
  - -m
  - cobrawap.pipeline.stage04_wave_detection.scripts.trigger_clustering

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Detects waves by clustering triggers that are close to each other in time
  and space. The input must contain the Event `transitions`. The result is
  the Event `wavefronts`.

  Runs the block script of Cobrawap 0.2.3 without changes.

  Documentation: https://cobrawap.readthedocs.io/en/v0.2.3/stage04_wave_detection.html

label: cobrawap-wave-detection-trigger-clustering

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
  metric:
    type: string
    label: "Metric used by sklearn.cluster.DBSCAN (default: euclidean)"
    default: "euclidean"
    inputBinding:
      prefix: --metric
  time_space_ratio:
    type: float
    label: "Factor applied to the time values (default: 1)"
    default: 1
    inputBinding:
      prefix: --time_space_ratio
  neighbour_distance:
    type: float
    label: "Maximum distance between neighboring triggers, the parameter eps of sklearn.cluster.DBSCAN (default: 30)"
    default: 30
    inputBinding:
      prefix: --neighbour_distance
  min_samples:
    type: int
    label: "Minimum number of triggers that form a wavefront (default: 10)"
    default: 10
    inputBinding:
      prefix: --min_samples

outputs:
  trigger_clustering_output_file:
    type: File
    outputBinding:
      glob: "$(inputs.output)"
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
