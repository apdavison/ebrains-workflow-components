"""Unit tests for the elephant CLI scripts, butterworth_filter_cli.py and wavelet_transform_cli.py
(run inside the elephant image; see docs/developers.md). utils.py is covered by
test_utils.py."""

import neo
import numpy as np
import pytest
import quantities as pq

import butterworth_filter_cli
import wavelet_transform_cli
from utils import load_data, save_data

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
