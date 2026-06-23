#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: simulate_mouse512_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    # TODO: build & pin the mouse-TVB-512-AdEx image
    dockerPull: docker-registry.ebrains.eu/workflow-components/mouse-tvb-512-adex

doc:
     - "Run a single TVB-AdEx mouse (512-region) simulation and write Neo/NIX output."
     - "Runs ONE condition (one b_e value); the parameter sweep is a scatter at the workflow level, gathered with neo/merge_blocks before plotting."
     - "Output is a NIX file: one Segment named after the condition, one AnalogSignal per exported model variable (firing_rate_exc/inh in Hz, adaptation_exc/inh in nA), channels = regions, with the TVB parameter.json kept in the Block annotations."

label: mouse-tvb-512-adex-simulate

inputs:
  b_e:
    type: float
    label: "Excitatory spike-triggered adaptation (pA); the swept parameter"
    inputBinding:
      prefix: --b_e
  run_sim:
    type: float
    label: "Total simulation length in ms"
    inputBinding:
      prefix: --run_sim
  output_file:
    type: string
    label: "Path to the output NIX file (.nix)"
    inputBinding:
      prefix: --output_file
  seed:
    type: int?
    label: "Random seed (default: 10)"
    inputBinding:
      prefix: --seed
  external_input:
    type: float?
    label: "External input Iext (default: 0.000315)"
    inputBinding:
      prefix: --external_input
  label:
    type: string?
    label: "Segment/condition name (default: 'b_e=<value>')"
    inputBinding:
      prefix: --label
  variables:
    type: string?
    label: "Comma-separated model variables to export (default: E,I,W_e,W_i)"
    inputBinding:
      prefix: --variables

outputs:
  simulation_file:
    type: File
    outputBinding:
      glob: "$(inputs.output_file)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

requirements:
  InlineJavascriptRequirement: {}


s:identifier: TODO  # register a KG instance for this component
s:keywords: ["simulation"]
s:author:
  - class: s:Person
    s:name: Andrew Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:version: "v0.1"
s:dateCreated: "2026-06-23"
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
