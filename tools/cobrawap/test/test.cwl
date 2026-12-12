#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: Workflow

doc: |
  Tests the Cobrawap components with a full pipeline on synthetic data. The
  first step writes the input file, which holds planar waves on a grid of
  channels, with `make_test_data.py`, and the pipeline runs through all the
  stages of Cobrawap: data entry (the plot of the traces), processing, trigger
  detection, wave detection, and the characterization of the waves and of
  the waves in each channel. The blocks are connected as in the
  Snakefiles of Cobrawap 0.2.3, and the parameters not set by the inputs are
  those of its configuration templates. The test fails if a step fails, for
  example if no waves are detected.

label: cobrawap-test-workflow

requirements:
  MultipleInputFeatureRequirement: {}

inputs:
  plot_channels:
    type: int[]
    label: "Indices of the channels plotted after the processing and the trigger detection"
  macro_pixel_dim:
    type: int
    label: "Number of neighboring channels combined in each dimension"
  highpass_frequency:
    type: float
    label: "Lower bound of the frequency band, in Hz"
  lowpass_frequency:
    type: float
    label: "Upper bound of the frequency band, in Hz"
  transition_phase:
    type: float
    label: "Phase used as threshold for the upward transitions, in radians"
  neighbour_distance:
    type: float
    label: "Maximum distance between neighboring triggers of a wave"
  min_samples:
    type: int
    label: "Minimum number of triggers that form a wave"
  num_kmeans_cluster:
    type: int
    label: "Number of wave modes"

steps:
  # Synthetic recording with the annotations of the data entry stage
  make-test-data:
    run: make_test_data.cwl
    in: {}
    out: [data]

  # Stage 01: data entry
  plot-traces:
    run: ../data_entry_plot_traces.cwl
    in:
      data: make-test-data/data
      output: {default: traces.png}
      channels: plot_channels
    out: [plot_traces_output_file]

  # Stage 02: processing
  roi-selection:
    run: ../processing_roi_selection.cwl
    in:
      data: make-test-data/data
      output: {default: roi_selection.nix}
      output_img: {default: roi_selection.png}
    out: [roi_selection_output_file]

  background-subtraction:
    run: ../processing_background_subtraction.cwl
    in:
      data: roi-selection/roi_selection_output_file
      output: {default: background_subtraction.nix}
    out: [background_subtraction_output_file]

  spatial-downsampling:
    run: ../processing_spatial_downsampling.cwl
    in:
      data: background-subtraction/background_subtraction_output_file
      output: {default: spatial_downsampling.nix}
      macro_pixel_dim: macro_pixel_dim
    out: [spatial_downsampling_output_file]

  detrending:
    run: ../processing_detrending.cwl
    in:
      data: spatial-downsampling/spatial_downsampling_output_file
      output: {default: detrending.nix}
    out: [detrending_output_file]

  plot-power-spectrum:
    run: ../processing_plot_power_spectrum.cwl
    in:
      data: detrending/detrending_output_file
      output: {default: power_spectrum.png}
      highpass_frequency: highpass_frequency
      lowpass_frequency: lowpass_frequency
    out: [plot_power_spectrum_output_file]

  frequency-filter:
    run: ../processing_frequency_filter.cwl
    in:
      data: detrending/detrending_output_file
      output: {default: frequency_filter.nix}
      highpass_frequency: highpass_frequency
      lowpass_frequency: lowpass_frequency
      filter_function: {default: sosfiltfilt}
    out: [frequency_filter_output_file]

  zscore:
    run: ../processing_zscore.cwl
    in:
      data: frequency-filter/frequency_filter_output_file
      output: {default: processed_data.nix}
    out: [zscore_output_file]

  plot-processed-trace:
    run: ../processing_plot_processed_trace.cwl
    in:
      original_data: make-test-data/data
      data: zscore/zscore_output_file
      img_dir: {default: processed_traces}
      channels: plot_channels
    out: [plot_processed_trace_plots]

  # Stage 03: trigger detection
  hilbert-phase:
    run: ../trigger_detection_hilbert_phase.cwl
    in:
      data: zscore/zscore_output_file
      output: {default: trigger_times.nix}
      transition_phase: transition_phase
    out: [hilbert_phase_output_file]

  plot-trigger-times:
    run: ../trigger_detection_plot_trigger_times.cwl
    in:
      data: hilbert-phase/hilbert_phase_output_file
      output: {default: trigger_times}
      plot_channels: plot_channels
    out: [plot_trigger_times_plots]

  # Stage 04: wave detection
  trigger-clustering:
    run: ../wave_detection_trigger_clustering.cwl
    in:
      data: hilbert-phase/hilbert_phase_output_file
      output: {default: trigger_clustering.nix}
      neighbour_distance: neighbour_distance
      min_samples: min_samples
    out: [trigger_clustering_output_file]

  plot-clustering:
    run: ../wave_detection_plot_clustering.cwl
    in:
      data: trigger-clustering/trigger_clustering_output_file
      output: {default: wave_clusters.png}
      time_slice: {default: 10}
    out: [plot_clustering_output_file]

  optical-flow:
    run: ../wave_detection_optical_flow.cwl
    in:
      data: hilbert-phase/hilbert_phase_output_file
      output: {default: optical_flow.nix}
      output_img: {default: optical_flow.png}
      alpha: {default: 0.1}
      max_Niter: {default: 100}
      convergence_limit: {default: 0.0001}
      use_phases: {default: "True"}
    out: [optical_flow_output_file, optical_flow_output_img_file]

  wave-mode-clustering:
    run: ../wave_detection_wave_mode_clustering.cwl
    in:
      data: trigger-clustering/trigger_clustering_output_file
      output: {default: wave_mode_clustering.nix}
      output_img: {default: wave_modes.png}
      pca_dims: {default: 10}
      num_kmeans_cluster: num_kmeans_cluster
    out: [wave_mode_clustering_output_file, wave_mode_clustering_output_img_file]

  merge-wave-definitions:
    run: ../wave_detection_merge_wave_definitions.cwl
    in:
      data: trigger-clustering/trigger_clustering_output_file
      properties:
        source:
          - wave-mode-clustering/wave_mode_clustering_output_file
          - optical-flow/optical_flow_output_file
      output: {default: waves.nix}
    out: [merge_wave_definitions_output_file]

  # Stage 05: wave characterization
  wave-annotations:
    run: ../wave_characterization_annotations.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_annotations.csv}
    out: [annotations_output_file]

  wave-inter-wave-interval:
    run: ../wave_characterization_inter_wave_interval.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_inter_wave_interval.csv}
    out: [inter_wave_interval_output_file]

  wave-label-planar:
    run: ../wave_characterization_label_planar.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_label_planar.csv}
      alignment_threshold: {default: 0.9}
    out: [label_planar_output_file]

  wave-velocity-planar:
    run: ../wave_characterization_velocity_planar.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_velocity_planar.csv}
    out: [velocity_planar_output_file]

  wave-direction-planar:
    run: ../wave_characterization_direction_planar.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_direction_planar.csv}
      method: {default: optical_flow}
    out: [direction_planar_output_file]

  wave-merge-measures:
    run: ../wave_characterization_merge_dataframes.cwl
    in:
      data:
        source:
          - wave-annotations/annotations_output_file
          - wave-inter-wave-interval/inter_wave_interval_output_file
          - wave-label-planar/label_planar_output_file
          - wave-velocity-planar/velocity_planar_output_file
          - wave-direction-planar/direction_planar_output_file
      output: {default: wave-wise_measures.csv}
      output_img: {default: wave-wise_overview_measures.html}
    out: [merge_dataframes_output_file, merge_dataframes_output_img_file]

  # Stage 05: channel-wise wave characterization
  channel-annotations:
    run: ../channel_wave_characterization_annotations.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_annotations.csv}
    out: [annotations_output_file]

  channel-spatial-derivative:
    run: ../channel_wave_characterization_spatial_derivative.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_spatial_derivative.csv}
      interpolate: {default: "True"}
    out: [spatial_derivative_output_file]

  channel-velocity-local:
    run: ../channel_wave_characterization_velocity_local.cwl
    in:
      data: channel-spatial-derivative/spatial_derivative_output_file
      output: {default: wavefronts_velocity_local.csv}
    out: [velocity_local_output_file]

  channel-direction-local:
    run: ../channel_wave_characterization_direction_local.cwl
    in:
      data: channel-spatial-derivative/spatial_derivative_output_file
      output: {default: wavefronts_direction_local.csv}
    out: [direction_local_output_file]

  channel-inter-wave-interval-local:
    run: ../channel_wave_characterization_inter_wave_interval_local.cwl
    in:
      data: merge-wave-definitions/merge_wave_definitions_output_file
      output: {default: wavefronts_inter_wave_interval_local.csv}
    out: [inter_wave_interval_local_output_file]

  channel-merge-measures:
    run: ../channel_wave_characterization_merge_dataframes.cwl
    in:
      data:
        source:
          - channel-annotations/annotations_output_file
          - channel-velocity-local/velocity_local_output_file
          - channel-direction-local/direction_local_output_file
          - channel-inter-wave-interval-local/inter_wave_interval_local_output_file
      output: {default: channel-wise_measures.csv}
      output_img: {default: channel-wise_overview_measures.html}
      merge_key: {default: [channel_id, wavefronts_id]}
    out: [merge_dataframes_output_file, merge_dataframes_output_img_file]

outputs:
  traces:
    type: File
    outputSource: plot-traces/plot_traces_output_file
  power_spectrum:
    type: File
    outputSource: plot-power-spectrum/plot_power_spectrum_output_file
  processed_traces:
    type: Directory
    outputSource: plot-processed-trace/plot_processed_trace_plots
  trigger_times:
    type: Directory
    outputSource: plot-trigger-times/plot_trigger_times_plots
  wave_clusters:
    type: File
    outputSource: plot-clustering/plot_clustering_output_file
  optical_flow:
    type: File?
    outputSource: optical-flow/optical_flow_output_img_file
  wave_modes:
    type: File?
    outputSource: wave-mode-clustering/wave_mode_clustering_output_img_file
  waves:
    type: File
    outputSource: merge-wave-definitions/merge_wave_definitions_output_file
  wave_measures:
    type: File
    outputSource: wave-merge-measures/merge_dataframes_output_file
  wave_measures_overview:
    type: File?
    outputSource: wave-merge-measures/merge_dataframes_output_img_file
  channel_measures:
    type: File
    outputSource: channel-merge-measures/merge_dataframes_output_file
  channel_measures_overview:
    type: File?
    outputSource: channel-merge-measures/merge_dataframes_output_img_file
