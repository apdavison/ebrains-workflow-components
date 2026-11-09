#!/usr/bin/env cwl-runner
# The workflow whose CWLProv record is the converter tests' fixture (see make_fixture.sh). It has
# the inputs that cwltool leaves out of its record: a File given by its URL (remote_file), and a
# list merged from several sources (concat/files), one of them the output of an inline ExpressionTool.
# It also has a Directory output with the (fictitious) KG IDs of its files (gather), and a
# Directory input (list).
# Counting lines with wc and merging inputs with linkMerge are common CWL idioms, also used in the
# count-lines workflows of the CWL conformance tests (https://github.com/common-workflow-language/cwl-v1.2).
cwlVersion: v1.2
class: Workflow
label: "Converter test fixture"
requirements:
  InlineJavascriptRequirement: {}
  MultipleInputFeatureRequirement: {}
inputs:
  remote_file: File
  file_url: string
  token: string
outputs:
  combined:
    type: File
    outputSource: concat/combined
  note:
    type: File
    outputSource: describe/note
  listing:
    type: File
    outputSource: list/listing
steps:
  download:
    run: download.cwl
    in:
      url: file_url
    out: [downloaded_file]
  count_remote:
    run: count.cwl
    in:
      input_file: remote_file
    out: [count, summary]
  count_download:
    run: count.cwl
    in:
      input_file: download/downloaded_file
    out: [count, summary]
  describe:
    run:
      class: ExpressionTool
      inputs:
        remote: File
      outputs:
        note: File
      expression: |
        ${
          return {"note": {"class": "File", "basename": "note.txt",
                           "contents": "Counted the lines of " + inputs.remote.basename + "\n"}};
        }
    in:
      remote: remote_file
    out: [note]
  concat:
    run: concat.cwl
    in:
      token: token
      files:
        source: [count_remote/count, count_download/count, describe/note]
        linkMerge: merge_flattened
    out: [combined]
  gather:
    run: gather.cwl
    in:
      labels: {default: [first, second]}
      files:
        source: [count_remote/count, count_download/count]
        linkMerge: merge_flattened
    out: [gathered, gathered_file_ids]
  list:
    run: list.cwl
    in:
      folder: gather/gathered
    out: [listing]
