"""Unit tests for extract_ephys_features_cli.py (run inside the bluepyefe image; see docs/developers.md)."""

import json
from pathlib import Path

import extract_ephys_features_cli as cli

# The sample recordings used by the workflow test, in the parent test/ directory
TEST_DIR = Path(__file__).resolve().parent.parent
FEATURES = ["Spikecount", "mean_frequency", "ISI_CV", "AP1_amp", "AP_width"]


def test_parse_features_splits_on_commas():
    assert cli.parse_features("Spikecount,AP1_amp") == ["Spikecount", "AP1_amp"]
    assert cli.parse_features("Spikecount") == ["Spikecount"]


def test_extract_features_writes_requested_features(tmp_path):
    output_file = tmp_path / "features.json"
    cli.extract_features(
        input_file_current=str(TEST_DIR / "B95_Ch0_IDRest_107.ibw"),
        input_file_voltage=str(TEST_DIR / "B95_Ch3_IDRest_107.ibw"),
        output_file=output_file,
        features=FEATURES,
        current_unit="pA",
        voltage_unit="mV",
        time_unit="s",
        time_step=0.00025,
        ljp=14.0,
        protocol_name="IDRest",
    )
    efeatures = json.loads(output_file.read_text())
    assert set(FEATURES) <= set(efeatures)
    # the sample recording contains action potentials
    assert efeatures["Spikecount"] > 0


# Two-column text files (time, value), as in some EBRAINS datasets

import numpy
import pytest


def write_trace(path, t, values):
    numpy.savetxt(path, numpy.column_stack([t, values]))


def synthetic_idrest(tmp_path, n_spikes=5, dt=0.1):
    """A 3 s recording (in ms, pA, mV): a current step from 700 to 2700 ms, during which the
    voltage has n_spikes evenly spaced action potentials (1 ms triangles from -60 to +30 mV)."""
    t = numpy.arange(0, 3000, dt)
    current = numpy.where((t >= 700) & (t < 2700), 300.0, -50.0)
    voltage = numpy.full_like(t, -70.0)
    voltage[(t >= 700) & (t < 2700)] = -60.0
    for start in numpy.linspace(800, 2500, n_spikes):
        rise = (t >= start) & (t < start + 0.5)
        fall = (t >= start + 0.5) & (t < start + 1.0)
        voltage[rise] = -60.0 + 90.0 * (t[rise] - start) / 0.5
        voltage[fall] = 30.0 - 90.0 * (t[fall] - start - 0.5) / 0.5
    i_file, v_file = tmp_path / "trace_ch2.dat", tmp_path / "trace_ch3.dat"
    write_trace(i_file, t, current)
    write_trace(v_file, t, voltage)
    return i_file, v_file


def test_text_files_get_the_two_column_reader():
    assert cli.recording_reader_for("a_ch2.dat", "a_ch3.dat") is cli.two_column_reader
    assert cli.recording_reader_for("a.TXT", "b.txt") is cli.two_column_reader
    assert cli.recording_reader_for("a.ibw", "b.ibw") is None   # BluePyEfe chooses


def test_two_column_reader(tmp_path):
    i_file, v_file = synthetic_idrest(tmp_path)
    [trace] = cli.two_column_reader({"i_file": str(i_file), "v_file": str(v_file),
                                     "i_unit": "pA", "v_unit": "mV", "t_unit": "ms"})
    assert trace["dt"] == pytest.approx(0.1)
    assert len(trace["current"]) == len(trace["voltage"]) == 30000
    assert (trace["i_unit"], trace["v_unit"], trace["t_unit"]) == ("pA", "mV", "ms")


def test_traces_must_share_their_times(tmp_path):
    i_file, v_file = synthetic_idrest(tmp_path)
    t, v = cli.read_two_columns(v_file)
    write_trace(v_file, t + 0.05, v)
    with pytest.raises(ValueError, match="same times"):
        cli.two_column_reader({"i_file": str(i_file), "v_file": str(v_file),
                               "i_unit": "pA", "v_unit": "mV", "t_unit": "ms"})


def test_one_column_is_an_error(tmp_path):
    path = tmp_path / "one.dat"
    numpy.savetxt(path, numpy.arange(5.0))
    with pytest.raises(ValueError, match="two columns"):
        cli.read_two_columns(path)


def test_extract_features_from_text_files(tmp_path):
    # the time step comes from the time column, whatever --time_step says
    i_file, v_file = synthetic_idrest(tmp_path, n_spikes=5)
    output_file = tmp_path / "features.json"
    cli.extract_features(
        input_file_current=str(i_file), input_file_voltage=str(v_file),
        output_file=output_file, features=["Spikecount", "mean_frequency"],
        current_unit="pA", voltage_unit="mV", time_unit="ms", time_step=0.00025,
        ljp=0.0, protocol_name="IDRest",
    )
    efeatures = json.loads(output_file.read_text())
    assert efeatures["Spikecount"] == 5
    # 5 spikes from 800 to 2500 ms in a 2 s step: a few Hz, not kHz
    assert 1 < efeatures["mean_frequency"] < 10
