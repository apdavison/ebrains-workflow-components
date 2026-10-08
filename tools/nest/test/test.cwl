#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: Workflow

doc:
     - "NEST Simulation test"
     - "Simulates a random balanced network (Brunel, 2000) with 2000 excitatory and 500 inhibitory neurons driven by Poisson input, and collects the spike times of both populations."

label: nest-simulation-test-workflow

inputs:
  network_file:
    type: File
    label: "JSON file with the network and kernel definitions"
  output_dir_path:
    type: string
    label: "Path to the folder where the simulation output files are saved"
  simulation_time:
    type: float?
    label: "Simulation time in milliseconds. If not defined, it is read from the JSON file."
  excitatory_spike_filename:
    type: string
    label: "Filename of the spike recorder output of the excitatory population"
  inhibitory_spike_filename:
    type: string
    label: "Filename of the spike recorder output of the inhibitory population"

steps:
  test-nest-simulation:
    run: ../nest_simulation.cwl
    in:
      network_file: network_file
      output_dir_path: output_dir_path
      simulation_time: simulation_time
    out: [output_dir]

  # Select the spike recorder files from the output folder. The glob uses
  # parameter references only, so no JavaScript engine is required.
  test-collect-spike-files:
    run:
      class: CommandLineTool
      baseCommand: "true"
      requirements:
        InitialWorkDirRequirement:
          listing:
            - $(inputs.output_dir)
      inputs:
        output_dir: Directory
        excitatory_spike_filename: string
        inhibitory_spike_filename: string
      outputs:
        excitatory_spikes:
          type: File
          outputBinding:
            glob: $(inputs.output_dir.basename)/$(inputs.excitatory_spike_filename)
        inhibitory_spikes:
          type: File
          outputBinding:
            glob: $(inputs.output_dir.basename)/$(inputs.inhibitory_spike_filename)
    in:
      output_dir: test-nest-simulation/output_dir
      excitatory_spike_filename: excitatory_spike_filename
      inhibitory_spike_filename: inhibitory_spike_filename
    out: [excitatory_spikes, inhibitory_spikes]

outputs:
  excitatory_spikes:
    type: File
    outputSource: test-collect-spike-files/excitatory_spikes
  inhibitory_spikes:
    type: File
    outputSource: test-collect-spike-files/inhibitory_spikes
