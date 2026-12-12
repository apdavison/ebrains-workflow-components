#!/usr/bin/env cwl-runner
cwlVersion: v1.2

class: Workflow

label: elephant-test-workflow

doc: |
  Tests all elephant components on one NIX file whose segment holds a
  three-channel LFP and five spike trains (see README.md). The LFP is
  low-pass filtered, and the filtered signal is z-scored, Hilbert and wavelet
  transformed, and cross-correlated. The power spectra are estimated from the
  unfiltered LFP. The spike trains are analysed with the instantaneous rate,
  the interval statistics, the mean firing rate and the time histogram. The
  test fails if any step fails.

inputs:
  input_file:
    type: File
    label: "NIX file with an LFP AnalogSignal and SpikeTrains in its first segment"

steps:
  test-butterworth-filter:
    run: ../butterworth_filter.cwl
    in:
      input_file: input_file
      output_file: {default: filtered.nix}
      lowpass_frequency: {default: "100 Hz"}
      order: {default: 4}
      filter_function: {default: filtfilt}
      action: {default: new}
    out: [butterworth_output_file]

  # The z-scored signal is added to the filtered signal
  test-zscore:
    run: ../zscore.cwl
    in:
      input_file: test-butterworth-filter/butterworth_output_file
      output_file: {default: zscored.nix}
      action: {default: update}
    out: [zscore_output_file]

  test-hilbert-transform:
    run: ../hilbert_transform.cwl
    in:
      input_file: test-butterworth-filter/butterworth_output_file
      output_file: {default: hilbert.nix}
      output: {default: [envelope, phase]}
      action: {default: new}
    out: [hilbert_transform_output_file]

  test-wavelet-transform:
    run: ../wavelet_transform.cwl
    in:
      input_file: test-butterworth-filter/butterworth_output_file
      output_file: {default: wavelet.npz}
      frequency: {default: "5:40:35"}
    out: [wavelet_transform_output_file, visualization_plots_pdf]

  test-cross-correlation-function:
    run: ../cross_correlation_function.cwl
    in:
      input_file: test-butterworth-filter/butterworth_output_file
      output_file: {default: cross_correlation.npz}
      channel_pairs: {default: ["0,1", "0,2"]}
      n_lags: {default: 100}
      scaleopt: {default: coeff}
    out: [cross_correlation_function_output_file, visualization_plots_pdf]

  test-welch-power-spectrum:
    run: ../welch_power_spectrum.cwl
    in:
      input_file: input_file
      output_file: {default: welch_psd.npz}
      frequency_resolution: {default: "1 Hz"}
    out: [welch_power_spectrum_output_file, visualization_plots_pdf]

  test-multitaper-power-spectrum:
    run: ../multitaper_power_spectrum.cwl
    in:
      input_file: input_file
      output_file: {default: multitaper_psd.npz}
      peak_resolution: {default: "2 Hz"}
    out: [multitaper_power_spectrum_output_file, visualization_plots_pdf]

  test-instantaneous-rate:
    run: ../instantaneous_rate.cwl
    in:
      input_file: input_file
      output_file: {default: rates.nix}
      sampling_period: {default: "1 ms"}
      kernel: {default: GaussianKernel}
      kernel_sigma: {default: "50 ms"}
      action: {default: new}
    out: [instantaneous_rate_output_file, visualization_plots_pdf]

  test-spike-interval-statistics:
    run: ../spike_interval_statistics.cwl
    in:
      input_file: input_file
      output_file: {default: interval_statistics.npz}
      measures: {default: [cv, cv2, lv, lvr]}
    out: [spike_interval_statistics_output_file, visualization_plots_pdf]

  test-mean-firing-rate:
    run: ../mean_firing_rate.cwl
    in:
      input_file: input_file
      output_file: {default: mean_firing_rates.npz}
      start_time: {default: "0.5 s"}
      stop_time: {default: "1.5 s"}
    out: [mean_firing_rate_output_file]

  test-time-histogram:
    run: ../time_histogram.cwl
    in:
      input_file: input_file
      output_file: {default: time_histogram.nix}
      bin_size: {default: "100 ms"}
      output: {default: rate}
      action: {default: new}
    out: [time_histogram_output_file, visualization_plots_pdf]

outputs:
  filtered_file:
    type: File
    outputSource: test-butterworth-filter/butterworth_output_file
  zscored_file:
    type: File
    outputSource: test-zscore/zscore_output_file
  hilbert_file:
    type: File
    outputSource: test-hilbert-transform/hilbert_transform_output_file
  wavelet_file:
    type: File
    outputSource: test-wavelet-transform/wavelet_transform_output_file
  wavelet_plots:
    type: File[]
    outputSource: test-wavelet-transform/visualization_plots_pdf
  cross_correlation_file:
    type: File
    outputSource: test-cross-correlation-function/cross_correlation_function_output_file
  cross_correlation_plots:
    type: File[]
    outputSource: test-cross-correlation-function/visualization_plots_pdf
  welch_file:
    type: File
    outputSource: test-welch-power-spectrum/welch_power_spectrum_output_file
  welch_plots:
    type: File[]
    outputSource: test-welch-power-spectrum/visualization_plots_pdf
  multitaper_file:
    type: File
    outputSource: test-multitaper-power-spectrum/multitaper_power_spectrum_output_file
  multitaper_plots:
    type: File[]
    outputSource: test-multitaper-power-spectrum/visualization_plots_pdf
  rate_file:
    type: File
    outputSource: test-instantaneous-rate/instantaneous_rate_output_file
  rate_plots:
    type: File[]
    outputSource: test-instantaneous-rate/visualization_plots_pdf
  interval_statistics_file:
    type: File
    outputSource: test-spike-interval-statistics/spike_interval_statistics_output_file
  interval_statistics_plots:
    type: File[]
    outputSource: test-spike-interval-statistics/visualization_plots_pdf
  mean_firing_rate_file:
    type: File
    outputSource: test-mean-firing-rate/mean_firing_rate_output_file
  time_histogram_file:
    type: File
    outputSource: test-time-histogram/time_histogram_output_file
  time_histogram_plots:
    type: File[]
    outputSource: test-time-histogram/visualization_plots_pdf
