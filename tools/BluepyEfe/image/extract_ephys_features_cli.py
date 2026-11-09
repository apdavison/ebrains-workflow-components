#!/usr/bin/env python
"""
Extract electrophysiological features from single cell intracellular
recordings.

The recordings are read by BluePyEfe, which chooses a reader from the files'
extension (e.g. Igor .ibw, NWB, Axon .abf), except for two-column text files
(.dat or .txt: time and value, one sample per line, as in some EBRAINS
datasets), which are read here.
"""

import argparse
from pathlib import Path

import numpy

from bluepyefe.cell import Cell
from bluepyefe.tools import dict_to_json


TEXT_EXTENSIONS = (".dat", ".txt")


def read_two_columns(path):
    """Time and values from a text file with two whitespace-separated columns."""
    data = numpy.loadtxt(path, ndmin=2)
    if data.shape[1] != 2:
        raise ValueError(f"{path}: expected two columns (time and value), found {data.shape[1]}")
    return data[:, 0], data[:, 1]


def two_column_reader(in_data):
    """
    A BluePyEfe recording reader for a current and a voltage trace in two-column text files
    (time, value), sampled at the same times. The time step is taken from the time column, in
    the time unit given in the metadata ("t_unit").
    """
    t_i, current = read_two_columns(in_data["i_file"])
    t_v, voltage = read_two_columns(in_data["v_file"])
    if len(t_i) != len(t_v) or not numpy.allclose(t_i, t_v):
        raise ValueError("The current and voltage traces aren't sampled at the same times")
    steps = numpy.diff(t_v)
    dt = float(numpy.median(steps))
    if dt <= 0 or not numpy.allclose(steps, dt, rtol=1e-3):
        raise ValueError("The traces aren't sampled at regular intervals")
    return [{
        "current": current,
        "voltage": voltage,
        "dt": dt,
        "i_unit": in_data["i_unit"],
        "v_unit": in_data["v_unit"],
        "t_unit": in_data["t_unit"],
    }]


def recording_reader_for(*paths):
    """The reader to use for these files, or None to let BluePyEfe choose."""
    if all(Path(p).suffix.lower() in TEXT_EXTENSIONS for p in paths):
        return two_column_reader
    return None


# CLI parsing

def parse_features(value):
    return value.split(",")


CLI = argparse.ArgumentParser()
CLI.add_argument("--input_file_current", nargs='?', type=str, required=True,
                 help="path with current measurement of the recording")
CLI.add_argument("--input_file_voltage", nargs='?', type=str, required=True,
                 help="path with voltage measurement of the recording")
CLI.add_argument("--output_file", nargs='?', type=Path, required=True,
                 help="save file with extracted features to path")
CLI.add_argument("--features", nargs='?', type=parse_features, required=True,
                 help="features to extract, separated by comma")
CLI.add_argument("--current_unit", nargs='?', type=str,
                 default='pA',
                 help='units of the current measurement')
CLI.add_argument("--voltage_unit", nargs='?', type=str,
                 default='mV',
                 help='units of the voltage measurement')
CLI.add_argument("--time_unit", nargs='?', type=str,
                 default='s',
                 help='units of the time measurement')
CLI.add_argument("--time_step", nargs='?', type=float,
                 default=0.00025,
                 help='sampling period, in the time unit (not used for text files, '
                      'whose time column gives it)')
CLI.add_argument("--ljp", nargs='?', type=float,
                 default=14.0,
                 help='ljp')
CLI.add_argument("--protocol_name", nargs='?', type=str, required=True,
                 help='name of the experimental protocol')


def extract_features(input_file_current, input_file_voltage,
                     output_file, features, current_unit,
                     voltage_unit, time_unit, time_step,
                     ljp, protocol_name):

    # Create Cell component to load the recordings
    cell = Cell(name="Default Cell")

    # Metadata dictionary to load the recordings
    files_metadata = {
        "i_file": input_file_current,
        "v_file": input_file_voltage,
        "i_unit": current_unit,
        "v_unit": voltage_unit,
        "t_unit": time_unit,
        "dt": time_step,
        "ljp": ljp,
    }
    reader = recording_reader_for(input_file_current, input_file_voltage)
    if reader is two_column_reader:
        # the time column gives the time step; BluePyEfe would use "dt" instead
        del files_metadata["dt"]

    cell.read_recordings(protocol_data=[files_metadata],
                         protocol_name=protocol_name,
                         recording_reader=reader)

    cell.extract_efeatures(protocol_name=protocol_name,
                           efeatures=features)

    dict_to_json(cell.recordings[0].efeatures, output_file)


if __name__ == '__main__':
    args, unknown = CLI.parse_known_args()
    extract_features(**vars(args))
