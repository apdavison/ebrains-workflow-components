#!/usr/bin/env cwltool
# Gathers files into a folder, as the kg component's dataset download does: a Directory output
# <x> and a list of the files' (here fictitious) KG IDs, <x>_file_ids. Its inputs have a prefix
# before each item (--file), and it takes a list of plain values (labels).
cwlVersion: v1.2
class: CommandLineTool
label: "Gather files (fixture)"
baseCommand:
  - sh
  - -c
  - |
    mkdir gathered; n=0
    while [ $# -gt 0 ]; do
      if [ "$1" = --file ]; then n=$((n + 1)); cp "$2" "gathered/$n-$(basename "$2")"; shift 2; else shift; fi
    done
  - gather
requirements:
  InlineJavascriptRequirement: {}
hints:
  DockerRequirement:
    dockerPull: example.org/fixtures/coreutils:1.0
inputs:
  labels:
    type: string[]
    inputBinding:
      position: 1
      prefix: --labels
  files:
    type:
      type: array
      items: File
      inputBinding:
        prefix: --file
    inputBinding:
      position: 2
outputs:
  gathered:
    type: Directory
    outputBinding:
      glob: gathered
  gathered_file_ids:
    type: string[]
    outputBinding:
      outputEval: |
        ${ return inputs.files.map(function (f, i) { return "00000000-0000-0000-0000-00000000000" + (i + 1); }); }
s:keywords: ["data transfer"]
$namespaces:
  s: https://schema.org/
