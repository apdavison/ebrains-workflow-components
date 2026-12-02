#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: extract_ephys_features_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/bluepyefe:latest

doc: |
  Extracts electrophysiological features (eFEL features, such as the spike count or action
  potential amplitude) from a single-cell intracellular recording, using BluePyEfe. The recording
  is given as two files, one with the injected current and one with the recorded voltage; the
  features to extract are given as a comma-separated list of eFEL feature names. The features
  extracted for the named protocol are saved as a JSON file.

  Documentation: https://bluepyefe.readthedocs.io/en/latest/_autosummary/bluepyefe.extract.html

label: bluepyefe-extract-ephys-features


# The inputs for this process.
inputs:
  input_file_current:
    type: File
    label: "Input file for the electrical current."
    inputBinding:
      position: 1
      prefix: --input_file_current
  input_file_voltage:
    type: File
    label: "Input file for the electrical voltage."
    inputBinding:
      position: 2
      prefix: --input_file_voltage
  output_file:
    type: string
    inputBinding:
      position: 3
      prefix: --output_file
  features:
    type: string
    inputBinding:
      position: 4
      prefix: --features
  protocol_name:
    type: string
    inputBinding:
      position: 5
      prefix: --protocol_name
  current_unit:
    type: string?
    label: "Unit of the current (default: pA)"
    inputBinding:
      position: 6
      prefix: --current_unit
  voltage_unit:
    type: string?
    label: "Unit of the voltage (default: mV)"
    inputBinding:
      position: 7
      prefix: --voltage_unit
  time_unit:
    type: string?
    label: "Unit of time (default: s)"
    inputBinding:
      position: 8
      prefix: --time_unit
  time_step:
    type: float?
    label: "Sampling period, in the time unit (default: 0.00025); not used for two-column text files (.dat, .txt), whose time column gives it"
    inputBinding:
      position: 9
      prefix: --time_step
  ljp:
    type: float?
    label: "Liquid junction potential, in mV, subtracted from the voltage (default: 14)"
    inputBinding:
      position: 10
      prefix: --ljp
outputs:
  output_statistics:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr


s:keywords: ["data analysis", "electrophysiology", "feature extraction"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0001-7292-1982
    s:name: Moritz Kern
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
