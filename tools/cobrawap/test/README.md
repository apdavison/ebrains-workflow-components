The workflow `test.cwl` runs a full Cobrawap pipeline on synthetic data. Run it as CI does:

```
cwltool --parallel test.cwl inputs.yaml
```

The test fails if any step fails, for example if no waves are detected. It does not check the
values. Its first step, `make_test_data.cwl`, writes the input data (see below); the other
steps are connected as in the Snakefiles of Cobrawap 0.2.3:

- data entry: `data_entry_plot_traces.cwl` plots the input signals;
- processing: ROI selection, background subtraction, spatial downsampling, detrending,
  frequency filter and z-score, with the plots of the power spectrum and of the processed
  traces;
- trigger detection: `trigger_detection_hilbert_phase.cwl`, with the plot of the trigger times;
- wave detection: trigger clustering, with its plot, optical flow and wave mode clustering,
  merged by `wave_detection_merge_wave_definitions.cwl`;
- wave characterization: the measures of each wave and of the waves in each channel, merged
  into one table each.

The parameters not set in `inputs.yaml` are those of the configuration templates of the
release.

`synthetic_waves.nix` is written by `make_test_data.py`, in the first step of the workflow,
rather than kept in the repository. The seed of the simulation is fixed. Its block has one
segment that holds an `AnalogSignal` of a wide-field recording of 24 x 24 pixels at 25 Hz for
30 s. Planar waves cross the field of view at 2 mm/s, about every 1.5 s, in three directions.
The signal has the annotations that the Cobrawap blocks read: the array annotations `x_coords`
and `y_coords`, and the annotations `spatial_scale` (0.05 mm), `orientation_top` and
`orientation_right`.
