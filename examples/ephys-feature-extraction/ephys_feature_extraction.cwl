#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow
# keeps the token out of cwltool's logs, including --debug output; other runners ignore this hint
hints:
  cwltool:Secrets:
    secrets: [token]

label: Electrophysiological feature extraction
doc: |
  This workflow extracts electrophysiological features (eFEL features, such as the spike count,
  firing frequency or action potential amplitude) from a single-cell recording in a dataset in the
  EBRAINS Knowledge Graph, with BluePyEfe, and uploads them to EBRAINS Bucket storage.

  The steps are:

  1. download the recorded current and voltage traces from the dataset;
  2. extract the features for the protocol the recording follows (e.g. IDRest, a step of
     current);
  3. upload the features, as a JSON file.

requirements:
  InlineJavascriptRequirement: {}
  StepInputExpressionRequirement: {}

inputs:
  token:
    type: string
    label: "EBRAINS IAM token, for downloading from the Knowledge Graph and uploading to Bucket"
  dataset_version_uuid:
    type: string
    label: "UUID of the dataset version in the EBRAINS Knowledge Graph"
  current_file_path:
    type: string
    label: "Path, within the dataset, of the file with the injected current"
  voltage_file_path:
    type: string
    label: "Path, within the dataset, of the file with the recorded voltage"
  protocol_name:
    type: string
    label: "Name of the stimulation protocol (a BluePyEfe eCode, e.g. IDRest)"
  features:
    type: string
    label: "eFEL features to extract, separated by commas"
  current_unit:
    type: string?
    label: "Unit of the current (default: pA)"
  voltage_unit:
    type: string?
    label: "Unit of the voltage (default: mV)"
  time_unit:
    type: string?
    label: "Unit of time (default: s)"
  ljp:
    type: float?
    label: "Liquid junction potential, in mV, subtracted from the voltage (default: 14)"
  bucket_id:
    type: string
    label: "Name of the EBRAINS Bucket to upload the results to"
  output_folder:
    type: string
    label: "Folder within the bucket to upload the results to"

outputs:
  features_file:
    type: File
    outputSource: extract_features/output_statistics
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

  download_current:
    run: ../../tools/kg/download_KG_datafile.cwl
    in:
      # not passed to the tool: makes this step wait for the bucket check
      wait_for_bucket_check: check_bucket/checked_bucket_id
      token: token
      dataset_version_uuid: dataset_version_uuid
      datafile_path: current_file_path
    out: [downloaded_data, downloaded_data_file_id]

  download_voltage:
    run: ../../tools/kg/download_KG_datafile.cwl
    in:
      # not passed to the tool: makes this step wait for the bucket check
      wait_for_bucket_check: check_bucket/checked_bucket_id
      token: token
      dataset_version_uuid: dataset_version_uuid
      datafile_path: voltage_file_path
    out: [downloaded_data, downloaded_data_file_id]

  extract_features:
    run: ../../tools/BluepyEfe/extract_ephys_features.cwl
    in:
      input_file_current: download_current/downloaded_data
      input_file_voltage: download_voltage/downloaded_data
      protocol_name: protocol_name
      features: features
      current_unit: current_unit
      voltage_unit: voltage_unit
      time_unit: time_unit
      ljp: ljp
      output_file:
        source: voltage_file_path
        valueFrom: $(self.split("/").pop().replace(/\.[^.]*$/, "") + "-features.json")
    out: [output_statistics]

  push_bucket:
    run: ../../tools/storage/bucket_push_file.cwl
    in:
      token: token
      bucket_id: check_bucket/checked_bucket_id
      target_folder: output_folder
      files:
        source: extract_features/output_statistics
        valueFrom: $([self])
    out: [remote_files]


s:keywords: ["data analysis", "electrophysiology"]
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
