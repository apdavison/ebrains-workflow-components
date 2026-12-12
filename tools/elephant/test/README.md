The workflow `test.cwl` runs every Elephant component on `lfp_spikes.nix`. Run it as CI does:

```
cwltool test.cwl inputs.yaml
```

The test fails if any step fails. The steps are chained as follows:

- `butterworth_filter.cwl` low-pass filters the LFP at 100 Hz.
- `zscore.cwl`, `hilbert_transform.cwl`, `wavelet_transform.cwl` and
  `cross_correlation_function.cwl` process the filtered LFP. The z-score uses the `update`
  action, so its output file holds the filtered and the z-scored signal.
- `welch_power_spectrum.cwl` and `multitaper_power_spectrum.cwl` process the unfiltered LFP.
- `instantaneous_rate.cwl`, `spike_interval_statistics.cwl`, `mean_firing_rate.cwl` and
  `time_histogram.cwl` process the spike trains.

The parameters of each step are set as defaults in `test.cwl`, so `inputs.yaml` only gives the
input file.

`lfp_spikes.nix` is synthetic and written by `make_test_data.py`. Its block has one segment that
holds:

- an `AnalogSignal` of 2 s at 1 kHz with three channels: a 5 Hz sine, the same sine delayed by
  25 ms, and a 40 Hz sine, each of 1 mV amplitude with Gaussian noise of 0.2 mV standard
  deviation;
- five Poisson `SpikeTrain`s of 5, 10, 20, 40 and 80 Hz over the same 2 s.

`*.nix` files are git-ignored, so the data file is tracked with `git add -f`. To write it again,
run the script inside the Elephant image:

```
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD:/test" -w /test \
    --entrypoint python docker-registry.ebrains.eu/workflow-components/elephant:latest \
    make_test_data.py
```
