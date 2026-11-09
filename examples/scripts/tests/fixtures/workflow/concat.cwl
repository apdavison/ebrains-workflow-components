#!/usr/bin/env cwltool
# Concatenates files; takes a token as a command-line argument, as the storage components do
cwlVersion: v1.2
class: CommandLineTool
label: "Concatenate files (fixture)"
baseCommand: [sh, -c, 'shift; cat "$@"', concat]
hints:
  DockerRequirement:
    dockerPull: example.org/fixtures/coreutils:1.0
stdout: combined.txt
inputs:
  token:
    type: string
    inputBinding:
      position: 1
  files:
    type: File[]
    inputBinding:
      position: 2
outputs:
  combined:
    type: stdout
s:keywords: ["neuron morphology"]
$namespaces:
  s: https://schema.org/
