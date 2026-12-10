"""Unit tests for the elephant CLI scripts, butterworth_filter_cli.py, wavelet_transform_cli.py,
instantaneous_rate_cli.py and spike_interval_statistics_cli.py (run inside the elephant image; see
docs/developers.md). utils.py is covered by test_utils.py."""

import matplotlib.pyplot as plt
import neo
import numpy as np
import pytest
import quantities as pq

import butterworth_filter_cli
import instantaneous_rate_cli
import spike_interval_statistics_cli
import wavelet_transform_cli
from utils import load_data, parse_slice, save_data

SAMPLING_RATE = 1000 * pq.Hz


def write_tones(path, *signals):
    """Write a NIX file with one AnalogSignal per item of `signals`: the sum of sine waves at the
    frequencies (Hz) in the item, each of amplitude 1, 2 s at 1 kHz."""
    t = np.arange(0, 2, 1 / SAMPLING_RATE.magnitude)
    segment = neo.Segment()
    for frequencies in signals:
        data = sum(np.sin(2 * np.pi * f * t) for f in frequencies)
        segment.analogsignals.append(
            neo.AnalogSignal(data[:, np.newaxis], units="mV", sampling_rate=SAMPLING_RATE,
                             name="tones"))
    block = neo.Block(name="test block")
    block.segments.append(segment)
    io = neo.NixIO(str(path), mode="ow")
    io.write_block(block)
    io.close()
    return path


@pytest.fixture
def two_tone_file(tmp_path):
    """5 Hz plus 100 Hz."""
    return write_tones(tmp_path / "two_tones.nix", [5, 100])


@pytest.fixture
def one_tone_file(tmp_path):
    """5 Hz only."""
    return write_tones(tmp_path / "one_tone.nix", [5])


@pytest.fixture
def two_signal_file(tmp_path):
    """Two signals: 5 Hz only, and 8 Hz plus 100 Hz."""
    return write_tones(tmp_path / "two_signals.nix", [5], [8, 100])


def write_spike_trains(path, *blocks):
    """Write a NIX file with one Block per item of `blocks`, named "first", "second", ..., with one
    Segment that has one regular SpikeTrain per rate (Hz) in the item, from 0 to 2 s."""
    io = neo.NixIO(str(path), mode="ow")
    for block_name, rates in zip(["first", "second"], blocks):
        segment = neo.Segment(name=f"{block_name} segment")
        for rate in rates:
            # the first spike is half an interval after the start
            times = np.arange(0.5 / rate, 2, 1 / rate)
            segment.spiketrains.append(
                neo.SpikeTrain(times, units="s", t_stop=2, name=f"{block_name} {rate} Hz"))
        block = neo.Block(name=block_name)
        block.segments.append(segment)
        io.write_block(block)
    io.close()
    return path


def write_nest_spikes(path, spikes):
    """Write a NEST spike recorder file with the (sender, time in ms) pairs of `spikes`."""
    lines = [f"{sender}\t{time:.3f}\n" for sender, time in spikes]
    path.write_text("# NEST version: 3.10.0\n# RecordingBackendASCII version: 2\n"
                    "sender\ttime_ms\n" + "".join(lines))
    return path


@pytest.fixture
def spike_train_file(tmp_path, monkeypatch):
    """Block "first" with 10, 20 and 30 Hz, and block "second" with 40 and 50 Hz. The rate
    estimation writes its plot to the working directory, which is `tmp_path`."""
    monkeypatch.chdir(tmp_path)
    return write_spike_trains(tmp_path / "spike_trains.nix", [10, 20, 30], [40, 50])


def filter_lowpass(input_file, output_file, **kwargs):
    """Run the filter with a low-pass of 20 Hz, where `kwargs` replace the default parameters."""
    parameters = dict(
        input_file=input_file, input_format="NixIO", output_file=output_file,
        output_format="NixIO", highpass_frequency=None, lowpass_frequency=20 * pq.Hz,
        order=4, filter_function="filtfilt", block_index=0, block_name=None,
        segment_index=0, analog_signal_index=0, action="new",
    )
    butterworth_filter_cli.butterworth_filter(**{**parameters, **kwargs})


def transform(input_file, output_file, **kwargs):
    """Run the wavelet transform at 5 Hz, where `kwargs` replace the default parameters, and return
    the coefficients."""
    parameters = dict(
        input_file=input_file, input_format="NixIO", output_file=output_file,
        block_index=0, block_name=None, segment_index=0, analog_signal_index=0,
        visualization_plots=False, frequency=np.array([5.0]), n_cycles=6.0,
        sampling_frequency=SAMPLING_RATE.magnitude, zero_padding=True,
        start_time=None, stop_time=None,
    )
    wavelet_transform_cli.wavelet_transform(**{**parameters, **kwargs})
    return np.load(output_file)["0"]


def estimate_rate(input_file, output_file, **kwargs):
    """Estimate the rates of all spike trains with a Gaussian kernel of 100 ms, where `kwargs`
    replace the default parameters."""
    parameters = dict(
        input_file=input_file, input_format=None, output_file=output_file, output_format=None,
        sampling_period=1 * pq.ms, kernel="GaussianKernel", kernel_sigma=100 * pq.ms,
        cutoff=5.0, start_time=None, stop_time=None, trim=False, center_kernel=True,
        border_correction=False, pool_spike_trains=False, block_index=None, block_name=None,
        segment_index=0, spike_train_index=parse_slice("all"), action="new",
        visualization_plots=False,
    )
    instantaneous_rate_cli.instantaneous_rate(**{**parameters, **kwargs})


def interior_mean(rates):
    """The mean rate (Hz) of each channel from 0.5 to 1.5 s, away from the edge effects."""
    window = rates.time_slice(0.5 * pq.s, 1.5 * pq.s)
    return window.rescale(pq.Hz).magnitude.mean(axis=0)


@pytest.mark.parametrize("value, expected", [
    ("10", [10.0]),
    ("10:30:5", [10.0, 15.0, 20.0, 25.0, 30.0]),   # start:stop:step, stop included
    ("2:4", [2.0, 3.0, 4.0]),                      # default step 1
])
def test_freq_list(value, expected):
    np.testing.assert_allclose(wavelet_transform_cli.freq_list(value), expected)


def test_butterworth_filter_removes_high_frequency(two_tone_file, tmp_path):
    output_file = tmp_path / "filtered.nix"
    butterworth_filter_cli.butterworth_filter(
        input_file=two_tone_file, input_format="NixIO", output_file=output_file,
        output_format="NixIO", highpass_frequency=None, lowpass_frequency=20 * pq.Hz,
        order=4, filter_function="filtfilt", block_index=0, block_name=None,
        segment_index=0, analog_signal_index=0, action="new",
    )
    block = load_data(output_file, input_format="NixIO", block_index=0)
    filtered = np.asarray(block.segments[0].analogsignals[0]).ravel()
    # with the 100 Hz component removed, what's left is the 5 Hz sine (amplitude 1)
    t = np.arange(len(filtered)) / SAMPLING_RATE.magnitude
    residual = filtered - np.sin(2 * np.pi * 5 * t)
    assert np.abs(residual[100:-100]).max() < 0.05   # ignore edge effects


def test_wavelet_transform_saves_coefficients_and_plot(one_tone_file, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)   # the plot is written to the working directory
    output_file = tmp_path / "out" / "wavelet.npz"
    frequency = wavelet_transform_cli.freq_list("5:100:95")   # [5, 100]
    wavelet_transform_cli.wavelet_transform(
        input_file=one_tone_file, input_format="NixIO", output_file=output_file,
        block_index=0, block_name=None, segment_index=0, analog_signal_index=0,
        visualization_plots=True, frequency=frequency, n_cycles=6.0,
        sampling_frequency=SAMPLING_RATE.magnitude, zero_padding=True,
        start_time=None, stop_time=None,
    )
    result = np.load(output_file)
    np.testing.assert_allclose(result["frequency"], [5.0, 100.0])
    coefficients = result["0"]
    assert coefficients.shape[0] == 2000   # one row per sample
    # the signal is a pure 5 Hz tone, so there is far more power at 5 Hz than at 100 Hz
    power = np.abs(coefficients).reshape(2000, -1)[200:-200].mean(axis=0)
    assert power[0] > 20 * power[1]
    assert (tmp_path / "wavelet_spectrum_0.pdf").exists()


def test_butterworth_filter_selects_analog_signal(two_signal_file, tmp_path):
    output_file = tmp_path / "filtered.nix"
    filter_lowpass(two_signal_file, output_file, analog_signal_index=1)
    block = load_data(output_file, input_format="NixIO", block_index=0)
    assert len(block.segments[0].analogsignals) == 1
    filtered = np.asarray(block.segments[0].analogsignals[0]).ravel()
    t = np.arange(len(filtered)) / SAMPLING_RATE.magnitude
    residual = filtered - np.sin(2 * np.pi * 8 * t)
    assert np.abs(residual[100:-100]).max() < 0.05   # ignore edge effects


@pytest.mark.parametrize("selection", [
    dict(block_index=None, block_name=None),            # the first block
    dict(block_index=None, block_name="test block"),
])
def test_block_selection(two_tone_file, tmp_path, selection):
    output_file = tmp_path / "filtered.nix"
    filter_lowpass(two_tone_file, output_file, **selection)
    assert output_file.exists()
    coefficients = transform(two_tone_file, tmp_path / "wavelet.npz", **selection)
    assert coefficients.shape[0] == 2000


@pytest.mark.parametrize("output_name", ["filtered.nix", "filtered.nwb"])
def test_butterworth_filter_output_format(two_tone_file, tmp_path, output_name):
    output_file = tmp_path / output_name
    # the output format is inferred from the file name
    filter_lowpass(two_tone_file, output_file, output_format=None)
    block = load_data(output_file, block_index=0)
    signal, = block.segments[0].analogsignals
    assert signal.shape == (2000, 1)


# NWB files cannot be updated
@pytest.mark.parametrize("extension, action, n_signals", [
    ("nix", "new", 1), ("nix", "replace", 1), ("nix", "update", 3),
    ("nwb", "new", 1), ("nwb", "replace", 1),
])
def test_butterworth_filter_action(two_signal_file, tmp_path, extension, action, n_signals):
    input_file = tmp_path / f"input.{extension}"
    save_data(load_data(two_signal_file, input_format="NixIO", block_index=0), input_file)
    contents = input_file.read_bytes()

    output_file = tmp_path / f"output.{extension}"
    filter_lowpass(input_file, output_file, input_format=None, output_format=None,
                   analog_signal_index=1, action=action)
    assert input_file.read_bytes() == contents

    original = load_data(input_file, block_index=0).segments[0].analogsignals
    saved = load_data(output_file, block_index=0).segments[0].analogsignals
    assert len(saved) == n_signals
    *kept, filtered = [np.asarray(signal).ravel() for signal in saved]
    for signal, kept_signal in zip(original, kept):
        np.testing.assert_array_equal(kept_signal, np.asarray(signal).ravel())
    t = np.arange(len(filtered)) / SAMPLING_RATE.magnitude
    residual = filtered - np.sin(2 * np.pi * 8 * t)
    assert np.abs(residual[100:-100]).max() < 0.05   # ignore edge effects


@pytest.mark.parametrize("action", ["replace", "update"])
def test_butterworth_filter_action_different_formats(two_tone_file, tmp_path, action):
    # NWB input and NIX output, as NWB files cannot be updated
    input_file = tmp_path / "input.nwb"
    save_data(load_data(two_tone_file, input_format="NixIO", block_index=0), input_file)
    output_file = tmp_path / "output.nix"
    with pytest.raises(ValueError, match="same format"):
        filter_lowpass(input_file, output_file, input_format="NWBIO", action=action)
    assert not output_file.exists()


def test_butterworth_filter_update_nwb(two_signal_file, tmp_path):
    input_file = tmp_path / "input.nwb"
    save_data(load_data(two_signal_file, input_format="NixIO", block_index=0), input_file)
    output_file = tmp_path / "output.nwb"
    with pytest.raises(ValueError, match="not supported for NWB"):
        filter_lowpass(input_file, output_file, input_format=None, output_format=None,
                       action="update")
    assert not output_file.exists()


def test_wavelet_transform_zero_padding(one_tone_file, tmp_path):
    padded = transform(one_tone_file, tmp_path / "padded.npz", zero_padding=True)
    unpadded = transform(one_tone_file, tmp_path / "unpadded.npz", zero_padding=False)
    # without padding, the start and the end of the signal are wrapped, so the edges differ most
    difference = np.abs(padded - unpadded).ravel()
    assert difference[0] > 100 * difference[1000]


@pytest.mark.parametrize("start_time, stop_time, n_samples", [
    (None, None, 2000), (0.5, None, 1500), (None, 0.5, 500), (0.5, 1.5, 1000),
])
def test_wavelet_transform_time_window(one_tone_file, tmp_path, start_time, stop_time, n_samples):
    coefficients = transform(one_tone_file, tmp_path / "wavelet.npz", n_cycles=2.0,
                             start_time=start_time, stop_time=stop_time)
    assert coefficients.shape[0] == n_samples


@pytest.mark.parametrize("visualization_plots, expected", [
    (False, []),
    (True, ["wavelet_spectrum_1.pdf"]),    # the index of the selected signal
])
def test_wavelet_transform_plot(two_signal_file, tmp_path, monkeypatch, visualization_plots,
                                expected):
    monkeypatch.chdir(tmp_path)   # the plot is written to the working directory
    transform(two_signal_file, tmp_path / "wavelet.npz", analog_signal_index=1,
              frequency=np.array([5.0, 8.0]), visualization_plots=visualization_plots)
    assert [path.name for path in tmp_path.glob("*.pdf")] == expected


@pytest.mark.parametrize("spike_train_index, pool_spike_trains, expected_rates", [
    ("1", False, [20]),
    ("1:2", False, [20, 30]),   # the stop of a range is included
    ("all", False, [10, 20, 30]),
    ("all", True, [20]),        # the mean over the spike trains
])
def test_instantaneous_rate_selection(spike_train_file, tmp_path, spike_train_index,
                                      pool_spike_trains, expected_rates):
    output_file = tmp_path / "rates.nix"
    estimate_rate(spike_train_file, output_file, spike_train_index=parse_slice(spike_train_index),
                  pool_spike_trains=pool_spike_trains)
    rates, = load_data(output_file, block_index=0).segments[0].analogsignals
    assert rates.shape == (2000, len(expected_rates))
    np.testing.assert_allclose(interior_mean(rates), expected_rates, rtol=1e-3)


def test_instantaneous_rate_auto_kernel(spike_train_file, tmp_path):
    output_file = tmp_path / "rates.nix"
    estimate_rate(spike_train_file, output_file, kernel="auto", kernel_sigma=None,
                  spike_train_index=0)
    rates, = load_data(output_file, block_index=0).segments[0].analogsignals
    assert rates.shape == (2000, 1)

    # Elephant estimates the kernel only for a single spike train
    with pytest.raises(ValueError, match="Cannot estimate a kernel for a list of spike trains"):
        estimate_rate(spike_train_file, tmp_path / "all_rates.nix", kernel="auto",
                      kernel_sigma=None)


@pytest.mark.parametrize("block_index, block_name, expected_rates", [
    (None, None, [10, 20, 30]),   # the first block
    (1, None, [40, 50]),
    (None, "second", [40, 50]),
])
def test_instantaneous_rate_block_selection(spike_train_file, tmp_path, block_index, block_name,
                                            expected_rates):
    output_file = tmp_path / "rates.nix"
    estimate_rate(spike_train_file, output_file, block_index=block_index, block_name=block_name)
    rates, = load_data(output_file, block_index=0).segments[0].analogsignals
    np.testing.assert_allclose(interior_mean(rates), expected_rates, rtol=1e-3)


def test_instantaneous_rate_time_window(spike_train_file, tmp_path):
    output_file = tmp_path / "rates.nix"
    estimate_rate(spike_train_file, output_file, start_time=0.5 * pq.s, stop_time=1.5 * pq.s)
    rates, = load_data(output_file, block_index=0).segments[0].analogsignals
    assert rates.t_start == 0.5 * pq.s
    assert rates.t_stop == 1.5 * pq.s
    assert rates.shape == (1000, 3)


# NWB files cannot be updated
@pytest.mark.parametrize("extension, action, n_spike_trains", [
    ("nix", "new", 0), ("nix", "replace", 0), ("nix", "update", 3),
    ("nwb", "new", 0), ("nwb", "replace", 0),
])
def test_instantaneous_rate_action(spike_train_file, tmp_path, extension, action,
                                   n_spike_trains):
    input_file = tmp_path / f"input.{extension}"
    save_data(load_data(spike_train_file, input_format="NixIO", block_index=0), input_file)
    contents = input_file.read_bytes()

    output_file = tmp_path / f"output.{extension}"
    estimate_rate(input_file, output_file, action=action)
    assert input_file.read_bytes() == contents

    segment, = load_data(output_file, block_index=0).segments
    assert len(segment.spiketrains) == n_spike_trains
    rates, = segment.analogsignals
    np.testing.assert_allclose(interior_mean(rates), [10, 20, 30], rtol=1e-3)


def test_instantaneous_rate_nest_input(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # senders 1 and 3 at regular rates of 10 and 20 Hz, from 0 to 2 s
    spikes = sorted([(1, time) for time in np.arange(50, 2000, 100)]
                    + [(3, time) for time in np.arange(25, 2000, 50)], key=lambda spike: spike[1])
    input_file = write_nest_spikes(tmp_path / "spikes.dat", spikes)

    output_file = tmp_path / "rates.nix"
    estimate_rate(input_file, output_file, stop_time=2 * pq.s)
    rates, = load_data(output_file, block_index=0).segments[0].analogsignals
    np.testing.assert_allclose(interior_mean(rates), [10, 20], rtol=1e-3)

    # the NEST file cannot be written, so it cannot be replaced or updated
    with pytest.raises(ValueError, match="same format"):
        estimate_rate(input_file, tmp_path / "updated.nix", input_format="NestIO",
                      stop_time=2 * pq.s, action="update")


@pytest.mark.parametrize("visualization_plots, expected", [
    (False, []),
    (True, ["instantaneous_firing_rate.pdf"]),
])
def test_instantaneous_rate_plot(spike_train_file, tmp_path, visualization_plots, expected):
    estimate_rate(spike_train_file, tmp_path / "rates.nix",
                  visualization_plots=visualization_plots)
    assert [path.name for path in tmp_path.glob("*.pdf")] == expected


@pytest.mark.parametrize("kwargs, expected_ticks, expected_sigma", [
    (dict(spike_train_index=parse_slice("1:2")), ["1 (0)", "2 (1)"], "σ = 100 ms"),
    (dict(spike_train_index=2), ["2 (0)"], "σ = 100 ms"),
    (dict(pool_spike_trains=True), ["pooled (0)"], "σ = 100 ms"),
    (dict(kernel="auto", kernel_sigma=None, spike_train_index=1), ["1 (0)"], "σ = 0.5485 s"),
])
def test_instantaneous_rate_plot_labels(spike_train_file, tmp_path, kwargs, expected_ticks,
                                        expected_sigma):
    estimate_rate(spike_train_file, tmp_path / "rates.nix", visualization_plots=True, **kwargs)
    # the plot is the last figure, which is not closed after saving
    ax, _ = plt.gcf().axes
    assert [label.get_text() for label in ax.get_yticklabels()] == expected_ticks
    assert ax.get_ylabel() == "Spike train index (channel)"
    assert ax.get_title().endswith(f"{expected_sigma})")
    plt.close("all")


def alternating_train(ratio):
    """A SpikeTrain with 10 intervals that alternate between 0.1 s and `ratio` times 0.1 s, from
    0 to 10 s."""
    intervals = [0.1, 0.1 * ratio] * 5
    return neo.SpikeTrain(0.05 + np.cumsum([0, *intervals]), units="s", t_stop=10)


def cv_of(ratios):
    """The CV of the alternating spike trains with the interval `ratios`."""
    ratios = np.asarray(ratios, dtype=float)
    return (ratios - 1) / (ratios + 1)


def write_blocks(path, blocks):
    """Write a NIX file with one Block per item of `blocks`, a dict from the Block name to its
    Segments, each a list of SpikeTrains."""
    io = neo.NixIO(str(path), mode="ow")
    for block_name, segments in blocks.items():
        block = neo.Block(name=block_name)
        for spiketrains in segments:
            segment = neo.Segment()
            segment.spiketrains.extend(spiketrains)
            block.segments.append(segment)
        io.write_block(block)
    io.close()
    return path


@pytest.fixture
def interval_file(tmp_path, monkeypatch):
    """Alternating spike trains with the interval ratios 1, 2, 3 (segment 0) and 4, 5, 6 (segment
    1) in block "first", and 7, 8 in block "second". The plots are written to the working
    directory, which is `tmp_path`."""
    monkeypatch.chdir(tmp_path)
    return write_blocks(tmp_path / "intervals.nix", {
        "first": [[alternating_train(r) for r in (1, 2, 3)],
                  [alternating_train(r) for r in (4, 5, 6)]],
        "second": [[alternating_train(r) for r in (7, 8)]],
    })


def measure_intervals(input_file, output_file, **kwargs):
    """Compute all ISI measures of all spike trains, where `kwargs` replace the default
    parameters, and return the saved arrays."""
    parameters = dict(
        input_file=input_file, input_format=None, output_file=output_file, block_index=None,
        block_name=None, segment_index=0, spike_train_index=parse_slice("all"),
        start_time=None, stop_time=None, measures=["cv", "cv2", "lv", "lvr"],
        lvr_refractory_period=5 * pq.ms, visualization_plots=False,
    )
    spike_interval_statistics_cli.spike_interval_statistics(**{**parameters, **kwargs})
    with np.load(output_file) as data:
        return {key: data[key] for key in data.files}


@pytest.mark.parametrize("spike_train_index, expected", [
    # intervals alternating between 0.1 and 0.3 s; LvR with R = 5 ms
    (2, dict(cv=0.5, cv2=1.0, lv=0.75, lvr=0.7875)),
    # regular intervals
    (0, dict(cv=0.0, cv2=0.0, lv=0.0, lvr=0.0)),
])
def test_spike_interval_statistics_values(interval_file, tmp_path, spike_train_index, expected):
    results = measure_intervals(interval_file, tmp_path / "stats.npz",
                                spike_train_index=spike_train_index)
    for measure, value in expected.items():
        np.testing.assert_allclose(results[measure], [value], atol=1e-12, err_msg=measure)


def test_spike_interval_statistics_too_few_intervals(tmp_path):
    # 0, 1 and 2 spikes, that is fewer than 2 intervals
    input_file = write_blocks(tmp_path / "few.nix", {"few": [[
        neo.SpikeTrain(times, units="s", t_stop=2) for times in ([], [0.5], [0.5, 1.0])]]})
    results = measure_intervals(input_file, tmp_path / "stats.npz")
    for measure in ("cv", "cv2", "lv", "lvr"):
        assert np.isnan(results[measure]).all(), measure


@pytest.mark.parametrize("segment_index, spike_train_index, expected_indices, ratios", [
    (0, parse_slice("all"), [0, 1, 2], [1, 2, 3]),
    (1, parse_slice("1:2"), [1, 2], [5, 6]),   # the stop of a range is included
    (1, 0, [0], [4]),
])
def test_spike_interval_statistics_selection(interval_file, tmp_path, segment_index,
                                             spike_train_index, expected_indices, ratios):
    results = measure_intervals(interval_file, tmp_path / "stats.npz",
                                segment_index=segment_index,
                                spike_train_index=spike_train_index)
    np.testing.assert_array_equal(results["spike_train_index"], expected_indices)
    assert results["segment_index"] == segment_index
    np.testing.assert_allclose(results["cv"], cv_of(ratios), atol=1e-12)


@pytest.mark.parametrize("block_index, block_name, ratios", [
    (None, None, [1, 2, 3]),   # the first block
    (1, None, [7, 8]),
    (None, "second", [7, 8]),
])
def test_spike_interval_statistics_block_selection(interval_file, tmp_path, block_index,
                                                   block_name, ratios):
    results = measure_intervals(interval_file, tmp_path / "stats.npz", block_index=block_index,
                                block_name=block_name)
    np.testing.assert_allclose(results["cv"], cv_of(ratios), atol=1e-12)


@pytest.mark.parametrize("start_time, stop_time, regular", [
    (None, None, False),
    (0 * pq.s, 1 * pq.s, True),
    (1 * pq.s, None, True),
    (None, 1 * pq.s, True),
])
def test_spike_interval_statistics_time_window(tmp_path, start_time, stop_time, regular):
    # 10 Hz from 0 to 1 s, and 50 Hz from 1 to 2 s: regular within each half
    times = np.concatenate([np.arange(0.05, 1, 0.1), np.arange(1.01, 2, 0.02)])
    input_file = write_blocks(tmp_path / "two_rates.nix", {"two rates": [[
        neo.SpikeTrain(times, units="s", t_stop=2)]]})
    results = measure_intervals(input_file, tmp_path / "stats.npz", start_time=start_time,
                                stop_time=stop_time)
    assert np.isclose(results["cv"][0], 0, atol=1e-12) == regular


def test_spike_interval_statistics_nest_input(tmp_path):
    # sender 1 alternates between intervals of 100 and 300 ms, and sender 3 is regular
    train = alternating_train(3).rescale(pq.ms).magnitude
    spikes = sorted([(1, time) for time in train]
                    + [(3, time) for time in np.arange(25, 3000, 50)], key=lambda spike: spike[1])
    input_file = write_nest_spikes(tmp_path / "spikes.dat", spikes)
    results = measure_intervals(input_file, tmp_path / "stats.npz", stop_time=3 * pq.s)
    np.testing.assert_allclose(results["cv"], [0.5, 0], atol=1e-9)
    np.testing.assert_array_equal(results["spike_train_index"], [0, 1])


def test_spike_interval_statistics_output_name(interval_file, tmp_path):
    # NumPy appends .npz to the name of a file it opens itself
    measure_intervals(interval_file, tmp_path / "stats")
    assert sorted(path.name for path in tmp_path.glob("stats*")) == ["stats"]


@pytest.mark.parametrize("visualization_plots, expected", [
    (False, []),
    (True, ["spike_interval_statistics_cv.pdf", "spike_interval_statistics_lvr.pdf"]),
])
def test_spike_interval_statistics_plot(interval_file, tmp_path, visualization_plots, expected):
    measure_intervals(interval_file, tmp_path / "stats.npz", measures=["cv", "lvr"],
                      visualization_plots=visualization_plots)
    assert sorted(path.name for path in tmp_path.glob("*.pdf")) == expected


def test_spike_interval_statistics_plot_labels(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # the single spike gives no interval, so it is not counted
    input_file = write_blocks(tmp_path / "mixed.nix", {"mixed": [[], [
        alternating_train(3), neo.SpikeTrain([0.5], units="s", t_stop=10)]]})
    plt.close("all")
    measure_intervals(input_file, tmp_path / "stats.npz", segment_index=1, measures=["cv", "lvr"],
                      visualization_plots=True)
    # one figure per measure, in the order of the measures, which are not closed after saving
    cv_ax, lvr_ax = (plt.figure(number).axes[0] for number in plt.get_fignums())
    assert cv_ax.get_xlabel() == "CV"
    assert lvr_ax.get_xlabel() == "LvR (R = 5 ms)"
    for ax in (cv_ax, lvr_ax):
        assert ax.get_ylabel() == "Count"
        assert ax.get_title() == "ISI variability (segment 1, n = 1 of 2)"
    plt.close("all")
