#!/usr/bin/env python

import argparse
from pathlib import Path

import numpy as np
import quantities as pq
from elephant.signal_processing import hilbert
from utils import load_data, save_data, prepare_data, select_data


CLI = argparse.ArgumentParser(allow_abbrev=False)
CLI.add_argument("--input_file", type=Path, required=True,
                 help="path with file with the input data")
CLI.add_argument("--input_format", type=str, default=None,
                 help="format of the input data")
CLI.add_argument("--output_file", type=Path, required=True,
                 help="path to the file where to write data")
CLI.add_argument("--output_format", type=str, default=None,
                 help="format of the output data. If not given, it is "
                      "inferred from the suffix of the output file")
# An integer padding is the number of samples of the padded signal
CLI.add_argument("--padding",
                 type=lambda value: int(value) if value.isdigit() else value,
                 required=True,
                 help="Zero-padding of the signal before the Fourier "
                      "transform: 'nextpow' pads to the next power of 2, "
                      "'none' does not pad, and an integer is the number of "
                      "samples of the padded signal")
CLI.add_argument("--output", nargs="+", required=True,
                 choices=["envelope", "phase", "analytic"],
                 help="Signals to store, each as its own AnalogSignal: the "
                      "amplitude envelope, in the units of the input "
                      "signal, the instantaneous phase, in radians, or the "
                      "dimensionless complex analytic signal. 'replace' "
                      "accepts only one")
CLI.add_argument("--block_index", type=int, default=None,
                 help="Index of the block to process. If neither the index "
                      "nor the name is given, the first block is processed")
CLI.add_argument("--block_name", type=str, default=None,
                 help="Name of the block to process")
CLI.add_argument("--segment_index", type=int, required=True,
                 help="Index of the segment to process")
CLI.add_argument("--analog_signal_index", type=int, required=True,
                 help="Index of the analog signal to process")
CLI.add_argument("--action", type=str, required=True,
                 help="Action on how to store the results with respect to "
                      "the original data: 'new' stores only the results, "
                      "'replace' stores a copy of the input file with the "
                      "data of the block replaced by the results, and "
                      "'update' stores a copy of the input file with the "
                      "results added to the segment. 'update' is not "
                      "available for NWB files, and 'replace' stores only "
                      "one output")


def hilbert_transform(
    input_file,
    input_format,
    output_file,
    output_format,
    padding,
    output,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    action,
):
    # The 'replace' action stores a single output in place of the data of
    # the block
    if action == "replace" and len(output) > 1:
        raise ValueError(
            f"The 'replace' action stores only one output, but {output} "
            "were selected. Select one output, or use the 'new' or 'update' "
            "action")

    # The first Block is processed if no Block is specified
    if block_index is None and block_name is None:
        block_index = 0

    # Load Block from which AnalogSignals will be selected
    block = load_data(
        input_file,
        input_format=input_format,
        block_index=block_index,
        block_name=block_name,
    )

    # Select the single AnalogSignal given by the CLI
    signal, = select_data(
        block, segment_index=segment_index,
        analog_signal_index=analog_signal_index
    )

    # Elephant returns the analytic signal as a dimensionless AnalogSignal
    analytic_signal = hilbert(signal, padding=padding)

    # Derive each selected output from the analytic signal, in the order of
    # the selection. The name of each output tells the outputs apart.
    transformed_signals = []
    for name in output:
        if name == "envelope":
            transformed_signal = analytic_signal.duplicate_with_new_data(
                np.abs(analytic_signal.magnitude), units=signal.units)
        elif name == "phase":
            transformed_signal = analytic_signal.duplicate_with_new_data(
                np.angle(analytic_signal.magnitude), units=pq.rad)
        else:
            transformed_signal = analytic_signal
        transformed_signal.name = (f"Hilbert {name} of {signal.name}"
                                   if signal.name else f"Hilbert {name}")
        transformed_signals.append(transformed_signal)

    # Prepare a Block to save the transformed AnalogSignals
    new_block = prepare_data(block, analog_signal=transformed_signals,
                             action=action, segment_index=segment_index)

    # Save Block
    save_data(new_block, output_file, output_format=output_format,
              action=action, source_file=input_file,
              source_format=input_format)


if __name__ == "__main__":
    args = CLI.parse_args()
    hilbert_transform(**vars(args))
