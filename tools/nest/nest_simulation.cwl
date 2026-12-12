#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: CommandLineTool
baseCommand: nest_simulation_cli.py

stdout: stdout.txt
stderr: stderr.txt

hints:
  DockerRequirement:
    dockerPull: docker-registry.ebrains.eu/workflow-components/nest:latest

doc: |
  Runs a simulation of a spiking neural network with the simulator NEST
  (https://www.nest-simulator.org). The model and the network are designed visually with the NEST
  Desktop GUI (https://nest-desktop.apps.ebrains.eu), which exports them, with the simulation
  settings, as a JSON project file: this file is the input of the component. The simulation time
  can be set to override the one in the file. During the simulation, recorders capture the
  activity of the network: spike recorders record spike times, and voltmeters and multimeters
  record membrane voltages and other state variables. Their data are saved as ASCII files in the
  output folder, for further analysis.

label: nest-simulation

# The inputs for this process.
inputs:
  network_file:
    type: File
    label: "A JSON file containing the definition of the network and kernel. This can be obtained by designing the network with the NEST Desktop GUI and exporting the project"
    inputBinding:
      prefix: --network_file
  output_dir_path:
    type: string
    label: "Path to the folder where output files are saved"
    inputBinding:
      prefix: --output_dir_path
  simulation_time:
    type: float?
    label: "Simulation time in milliseconds. If not defined, it will be read from the JSON file."
    inputBinding:
      prefix: --simulation_time
outputs:
  output_dir:
    type: Directory
    outputBinding:
      glob: "$(inputs.output_dir_path)"
  output_stdout:
    type: stdout
  output_stderr:
    type: stderr

s:keywords: ["simulation", "spiking neural network"]
s:author:
  - class: s:Person
    s:identifier: https://orcid.org/0000-0003-0503-5264
    s:name: Cristiano Köhler
s:codeRepository: https://gitlab.ebrains.eu/workflows/ewl
s:programmingLanguage: Python

$namespaces:
 s: https://schema.org/

$schemas:
 - https://schema.org/version/latest/schemaorg-current-http.rdf
