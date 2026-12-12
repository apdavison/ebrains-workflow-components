#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: [python, make_test_data.py]

requirements:
  InitialWorkDirRequirement:
    listing:
      - $(inputs.script)

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/cobrawap:latest

doc: |
  Writes the synthetic recording of the test workflow, `synthetic_waves.nix`,
  with `make_test_data.py`, in the Cobrawap image. The data are written by the
  test rather than kept in the repository; the seed of the simulation is fixed.

label: cobrawap-test-data

inputs:
  script:
    type: File
    label: "The script that writes the data"
    default:
      class: File
      location: make_test_data.py

outputs:
  data:
    type: File
    outputBinding:
      glob: synthetic_waves.nix
