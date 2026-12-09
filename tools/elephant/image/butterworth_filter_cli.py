#!/usr/bin/env python

import argparse
from pathlib import Path

from elephant.signal_processing import butter
from utils import load_data, save_data, prepare_data, select_data, quantity_arg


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
CLI.add_argument("--highpass_frequency", type=quantity_arg, default=None,
                 help="High-pass frequency cutoff")
CLI.add_argument("--lowpass_frequency", type=quantity_arg, default=None,
                 help="Low-pass frequency cutoff")
CLI.add_argument("--order", type=int, required=True, help="Filter order")
CLI.add_argument("--filter_function", type=str, required=True,
                 help="Filter function")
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
                      "available for NWB files")


def butterworth_filter(
    input_file,
    input_format,
    output_file,
    output_format,
    highpass_frequency,
    lowpass_frequency,
    order,
    filter_function,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    action,
):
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

    # Select AnalogSignals according to CLI parameters
    signals = select_data(
        block, segment_index=segment_index, analog_signal_index=analog_signal_index
    )

    # Iterate over all loaded AnalogSignals
    filtered_signals = [
        # Filter using Elephant butter function
        butter(
            signal=signal,
            highpass_frequency=highpass_frequency,
            lowpass_frequency=lowpass_frequency,
            order=order,
            filter_function=filter_function,
        )
        for signal in signals
    ]

    # Prepare a Block to save the filtered AnalogSignals
    new_block = prepare_data(block, analog_signal=filtered_signals, action=action,
                             segment_index=segment_index)

    # Save Block
    save_data(new_block, output_file, output_format=output_format, action=action,
              source_file=input_file, source_format=input_format)


if __name__ == "__main__":
    args = CLI.parse_args()
    butterworth_filter(**vars(args))
