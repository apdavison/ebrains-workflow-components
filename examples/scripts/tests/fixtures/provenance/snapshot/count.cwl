#!/usr/bin/env cwltool
# Counts the lines of a file; its record output has a field that is always null
cwlVersion: v1.2
class: CommandLineTool
label: "Count lines (fixture)"
baseCommand: [wc, -l]
requirements:
  InlineJavascriptRequirement: {}
hints:
  DockerRequirement:
    dockerPull: example.org/fixtures/coreutils:1.0
stdout: $(inputs.input_file.nameroot)-count.txt
inputs:
  input_file:
    type: File
    inputBinding:
      position: 1
outputs:
  count:
    type: stdout
  summary:
    type:
      type: record
      fields:
        name:
          type: string
          outputBinding:
            outputEval: $(inputs.input_file.basename)
        note:
          type: string?
          outputBinding:
            outputEval: $(null)
s:keywords: ["data analysis"]
$namespaces:
  s: https://schema.org/
