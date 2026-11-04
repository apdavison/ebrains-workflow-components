"""Unit tests for the elephant CLI scripts, butterworth_filter_cli.py and wavelet_transform_cli.py
(run inside the elephant image; see docs/developers.md). utils.py is covered by
test_utils.py."""

import neo
import numpy as np
import pytest
import quantities as pq

import butterworth_filter_cli
import wavelet_transform_cli
from utils import load_data

SAMPLING_RATE = 1000 * pq.Hz


def write_tones(path, frequencies):
    """Write a NIX file with one AnalogSignal: the sum of sine waves at `frequencies` (Hz), each
    of amplitude 1, 2 s at 1 kHz."""
    t = np.arange(0, 2, 1 / SAMPLING_RATE.magnitude)
    data = sum(np.sin(2 * np.pi * f * t) for f in frequencies)
    signal = neo.AnalogSignal(data[:, np.newaxis], units="mV", sampling_rate=SAMPLING_RATE,
                              name="tones")
    segment = neo.Segment()
    segment.analogsignals.append(signal)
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
