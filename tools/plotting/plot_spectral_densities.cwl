#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: plot_spectral_densities_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    # TODO: build & pin the plotting image (numpy + matplotlib)
    dockerPull: docker-registry.ebrains.eu/workflow-components/plotting

doc:
     - "Plot power spectral densities (PSDs) from a precomputed spectrum file."
     - "Consumes the .npz produced by elephant/compute_spectral_density; does no numerics beyond reducing the per-channel PSD to a mean +/- s.e.m. for display."
     - "Spectra are grouped by segment to lay out one panel each; within a panel one trace is drawn per signal, coloured by signal name (exc/inh)."
     - "Layout follows segment_index: a single segment gives one panel; multiple segments give one panel per segment side by side, reproducing the original SC3 multi-condition figure."

label: plotting-plot-spectral-densities

inputs:
  input_file:
    type: File
    label: "The .npz spectrum file produced by compute_spectral_density"
    inputBinding:
      prefix: --input_file
  output_file:
    type: string
    label: "Path to the output image file (format inferred from suffix, e.g. .png or .pdf)"
    inputBinding:
      prefix: --output_file
  segment_index:
    type: string?
    label: "Index or slice string of segments (panels) to show, by file order (default: all)"
    default: "all"
    inputBinding:
      prefix: --segment_index
  title:
    type: string?
    label: "Overall figure title (optional)"
    inputBinding:
      prefix: --title
  ymin:
    type: float?
    label: "Lower y-limit applied to every panel (optional)"
    inputBinding:
      prefix: --ymin
  ymax:
    type: float?
    label: "Upper y-limit applied to every panel (optional)"
    inputBinding:
      prefix: --ymax

outputs:
  spectral_density_plot:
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
s:keywords: ["visualization"]
s:author:
  - class: s:Person
    s:name: Andrew Davison
s:codeRepository: https://gitlab.ebrains.eu/workflows/components
s:version: "v0.1"
s:dateCreated: "2026-06-21"
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
