#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow
# keeps the token out of cwltool's logs, including --debug output; other runners ignore this hint
hints:
  cwltool:Secrets:
    secrets: [token]

label: Neuron morphology processing
doc: |
  This workflow processes a single neuron morphology (SWC, ASC or H5), given by its URL, with
  morph-tool, then uploads the results to EBRAINS Bucket storage.

  The steps are:

  1. download the morphology, so that the provenance record includes its checksum;
  2. convert the morphology to the H5 format, and back again;
  3. check that this round trip reproduces the original morphology exactly;
  4. simplify the morphology, removing points that deviate little from a straight line,
     and compare the result with the original;
  5. compute the surface area of the soma, as NEURON would;
  6. upload the H5 and simplified morphologies, and a summary of the results.

requirements:
  InlineJavascriptRequirement: {}
  MultipleInputFeatureRequirement: {}
  StepInputExpressionRequirement: {}

inputs:
  morphology_url:
    type: string
    label: "URL of the neuron morphology (SWC, ASC or H5)"
  epsilon:
    type: float
    label: "Tolerance for the simplification: points closer than this to a straight line are removed (µm)"
  rtol:
    type: float
    label: "Relative tolerance when comparing morphologies"
  atol:
    type: float
    label: "Absolute tolerance when comparing morphologies"
  token:
    type: string
    label: "EBRAINS IAM token for uploading to Bucket"
  bucket_id:
    type: string
    label: "Name of the EBRAINS Bucket to upload the results to"
  output_folder:
    type: string
    label: "Folder within the bucket to upload the results to"

outputs:
  h5_morphology:
    type: File
    outputSource: convert_to_h5/output_file
  simplified_morphology:
    type: File
    outputSource: simplify/output_morph
  summary:
    type: File
    outputSource: summarize/summary
  remote_files:
    type: Any
    outputSource: push_bucket/remote_files

steps:
  # the download steps wait for this check, so that a wrong bucket or missing write access fails
  # the run before any processing, even when an engine runs steps in parallel
  check_bucket:
    run: ../../tools/storage/bucket_check_access.cwl
    in:
      token: token
      bucket_id: bucket_id
      target_folder: output_folder
    out: [checked_bucket_id]

  download:
    run: ../../tools/storage/download_url.cwl
    in:
      # not passed to the tool: makes this step wait for the bucket check
      wait_for_bucket_check: check_bucket/checked_bucket_id
      url: morphology_url
    out: [downloaded_file]

  convert_to_h5:
    run: ../../tools/morph-tool/convert-file.cwl
    in:
      input_morph: download/downloaded_file
      output_morph:
        valueFrom: $(inputs.input_morph.nameroot.replace(/\.CNG$/, "") + ".h5")
      quiet: {default: false}
      noquiet: {default: false}
      nrn_order: {default: false}
      recenter: {default: false}
      single_point_soma: {default: false}
      sanitize: {default: false}
      ensure_NRN_area: {default: false}
    out: [output_file]

  convert_back:
    run: ../../tools/morph-tool/convert-file.cwl
    in:
      input_morph: convert_to_h5/output_file
      output_morph:
        valueFrom: $(inputs.input_morph.nameroot + "-round-trip.swc")
      quiet: {default: false}
      noquiet: {default: false}
      nrn_order: {default: false}
      recenter: {default: false}
      single_point_soma: {default: false}
      sanitize: {default: false}
      ensure_NRN_area: {default: false}
    out: [output_file]

  check_round_trip:
    run: ../../tools/morph-tool/diff.cwl
    in:
      input_file_morph1: download/downloaded_file
      input_file_morph2: convert_back/output_file
      rtol: rtol
      atol: atol
      quiet: {default: false}
      noquiet: {default: false}
    out: [identical]

  simplify:
    run: ../../tools/morph-tool/simplify.cwl
    in:
      input_file: download/downloaded_file
      epsilon: epsilon
      output_file:
        valueFrom: $(inputs.input_file.nameroot.replace(/\.CNG$/, "") + "-simplified.swc")
    out: [output_morph]

  compare_simplified:
    run: ../../tools/morph-tool/diff.cwl
    in:
      input_file_morph1: download/downloaded_file
      input_file_morph2: simplify/output_morph
      rtol: rtol
      atol: atol
      quiet: {default: false}
      noquiet: {default: false}
    out: [identical]

  soma_surface:
    run: ../../tools/morph-tool/soma-surface.cwl
    in:
      input_file: download/downloaded_file
      quiet: {default: false}
      noquiet: {default: false}
    out: [output_stdout]

  summarize:
    run:
      class: ExpressionTool
      inputs:
        morphology: File
        round_trip_identical: boolean
        simplified_identical: boolean
        epsilon: float
        soma_surface_output:
          type: File
          loadContents: true
      outputs:
        summary: File
      expression: |
        ${
          var match = inputs.soma_surface_output.contents.match(/Soma surface:\s*([-+0-9.eE]+)/);
          var summary = {
            "morphology": inputs.morphology.basename,
            "h5_round_trip_identical": inputs.round_trip_identical,
            "simplification_epsilon": inputs.epsilon,
            "simplified_identical": inputs.simplified_identical,
            "soma_surface": match ? parseFloat(match[1]) : null
          };
          return {"summary": {
            "class": "File",
            "basename": inputs.morphology.nameroot.replace(/\.CNG$/, "") + "-summary.json",
            "contents": JSON.stringify(summary, null, 2) + "\n"
          }};
        }
    in:
      morphology: download/downloaded_file
      round_trip_identical: check_round_trip/identical
      simplified_identical: compare_simplified/identical
      epsilon: epsilon
      soma_surface_output: soma_surface/output_stdout
    out: [summary]

  push_bucket:
    run: ../../tools/storage/bucket_push_file.cwl
    in:
      token: token
      bucket_id: check_bucket/checked_bucket_id
      target_folder: output_folder
      files:
        source: [convert_to_h5/output_file, simplify/output_morph, summarize/summary]
        linkMerge: merge_flattened
    out: [remote_files]


s:keywords: ["neuron morphology"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0002-4793-7541
    s:name: Andrew P. Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/
 cwltool: http://commonwl.org/cwltool#

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
