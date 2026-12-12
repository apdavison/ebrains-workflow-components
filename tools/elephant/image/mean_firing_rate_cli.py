#!/usr/bin/env python

import argparse
from pathlib import Path

import numpy as np
import quantities as pq
from elephant.statistics import mean_firing_rate as elephant_mean_firing_rate
from utils import (load_data, select_data, quantity_arg, parse_slice,
                   save_arrays)


CLI = argparse.ArgumentParser(allow_abbrev=False)
CLI.add_argument("--input_file", type=Path, required=True,
                 help="path with file with the input data")
CLI.add_argument("--input_format", type=str, default=None,
                 help="format of the input data")
CLI.add_argument("--output_file", type=Path, required=True,
                 help="path to the file where to write data")
CLI.add_argument("--start_time", type=quantity_arg, default=None,
                 help="Start time of the interval in which the rate is "
                      "computed. If not given, it is the start time of each "
                      "spike train")
CLI.add_argument("--stop_time", type=quantity_arg, default=None,
                 help="Stop time of the interval in which the rate is "
                      "computed. If not given, it is the stop time of each "
                      "spike train. Required for NEST spike recorder files")
CLI.add_argument("--block_index", type=int, default=None,
                 help="Index of the block to process. If neither the index "
                      "nor the name is given, the first block is processed")
CLI.add_argument("--block_name", type=str, default=None,
                 help="Name of the block to process")
CLI.add_argument("--segment_index", type=int, required=True,
                 help="Index of the segment to process")
CLI.add_argument("--spike_train_index", type=parse_slice, required=True,
                 help="Index of the spike trains to process: an integer, a "
                      "range with an inclusive stop (e.g., '4:10'), or "
                      "'all'")


def mean_firing_rate(input_file, input_format, output_file, start_time,
                     stop_time, block_index, block_name, segment_index,
                     spike_train_index):
    # The first Block is processed if no Block is specified
    if block_index is None and block_name is None:
        block_index = 0

    # Load Block from which SpikeTrains will be selected. NEST spike recorder
    # files are read only between the start and stop times.
    block = load_data(
        input_file,
        input_format=input_format,
        block_index=block_index,
        block_name=block_name,
        t_start=start_time,
        t_stop=stop_time,
    )

    # Select SpikeTrains according to CLI parameters
    spiketrains = select_data(
        block, segment_index=segment_index,
        spike_train_index=spike_train_index
    )

    # The index of each selected SpikeTrain in its Segment, in the order of
    # the selection
    n_spike_trains = len(block.segments[segment_index].spiketrains)
    spike_train_indices = np.atleast_1d(
        np.arange(n_spike_trains)[spike_train_index])

    # Compute the rate of each SpikeTrain in Hz using Elephant function. Only
    # the spikes between the start and stop times are counted.
    rates = [
        elephant_mean_firing_rate(spiketrain, t_start=start_time,
                                  t_stop=stop_time).rescale(pq.Hz).magnitude
        for spiketrain in spiketrains
    ]

    # The rates follow the order of the spike train indices
    save_arrays(output_file, mean_firing_rate=rates, units="Hz",
                spike_train_index=spike_train_indices,
                segment_index=segment_index)


if __name__ == "__main__":
    args = CLI.parse_args()
    mean_firing_rate(**vars(args))
