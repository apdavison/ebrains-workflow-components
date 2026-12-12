#!/usr/bin/env python

import argparse
from pathlib import Path

from elephant.signal_processing import zscore as elephant_zscore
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


def zscore(
    input_file,
    input_format,
    output_file,
    output_format,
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

    # Select the single AnalogSignal given by the CLI
    signal, = select_data(
        block, segment_index=segment_index,
        analog_signal_index=analog_signal_index
    )

    # Z-score each channel of the AnalogSignal. The input signal is kept, as
    # 'update' writes it together with the result.
    zscored_signal = elephant_zscore(signal, inplace=False)

    # Prepare a Block to save the z-scored AnalogSignal
    new_block = prepare_data(block, analog_signal=[zscored_signal],
                             action=action, segment_index=segment_index)

    # Save Block
    save_data(new_block, output_file, output_format=output_format,
              action=action, source_file=input_file,
              source_format=input_format)


if __name__ == "__main__":
    args = CLI.parse_args()
    zscore(**vars(args))
