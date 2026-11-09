#!/usr/bin/env cwltool
# Lists the files in a folder: a Directory input, given on the command line by its path
cwlVersion: v1.2
class: CommandLineTool
label: "List a folder (fixture)"
baseCommand: [ls, "-1"]
hints:
  DockerRequirement:
    dockerPull: example.org/fixtures/coreutils:1.0
stdout: listing.txt
inputs:
  folder:
    type: Directory
    inputBinding:
      position: 1
outputs:
  listing:
    type: stdout
s:keywords: ["data analysis"]
$namespaces:
  s: https://schema.org/
