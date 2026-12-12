#!/usr/bin/env python

import argparse
from pathlib import Path

import numpy as np
import quantities as pq
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from elephant.statistics import time_histogram as elephant_time_histogram
from utils import (load_data, save_data, prepare_data, select_data,
                   quantity_arg, parse_slice)


# Y-axis labels of the histogram for each type of output
OUTPUT_LABELS = {"counts": "Spike count",
                 "mean": "Mean spike count per spike train",
                 "rate": "Firing rate"}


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
CLI.add_argument("--bin_size", type=quantity_arg, required=True,
                 help="Width of the histogram bins")
CLI.add_argument("--start_time", type=quantity_arg, default=None,
                 help="Start time of the histogram. If not given, it is the "
                      "start time of the spike trains")
CLI.add_argument("--stop_time", type=quantity_arg, default=None,
                 help="Stop time of the histogram. If not given, it is the "
                      "stop time of the spike trains. Required for NEST "
                      "spike recorder files")
CLI.add_argument("--output", type=str, required=True,
                 choices=list(OUTPUT_LABELS),
                 help="Normalization of the histogram: 'counts' is the "
                      "spike count of all spike trains, 'mean' the spike "
                      "count averaged over the spike trains, and 'rate' the "
                      "mean spike count divided by the bin size, in Hz")
CLI.add_argument("--binary", action="store_true",
                 help="Count at most one spike per spike train and bin")
CLI.add_argument("--visualization_plots", action="store_true",
                 help="Generate a visualization plot of the histogram")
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
CLI.add_argument("--action", type=str, required=True,
                 help="Action on how to store the results with respect to "
                      "the original data: 'new' stores only the results, "
                      "'replace' stores a copy of the input file with the "
                      "data of the block replaced by the results, and "
                      "'update' stores a copy of the input file with the "
                      "results added to the segment. 'replace' requires a "
                      "NIX or NWB input file in the format of the output "
                      "file, and 'update' requires NIX input and output "
                      "files")


def _plot_time_histogram(histogram, output, binary, bin_size, time_units,
                         segment_index, n_spike_trains):
    fig, ax = plt.subplots(figsize=(10, 6))

    # The bin edges close with the stop time of the histogram
    times = histogram.times.rescale(time_units).magnitude
    time_edges = np.append(times,
                           histogram.t_stop.rescale(time_units).magnitude)
    ax.stairs(histogram.magnitude[:, 0], time_edges, fill=True)

    y_label = OUTPUT_LABELS[output]
    if output == "rate":
        y_label = f"{y_label} ({histogram.dimensionality.latex})"
    ax.set_ylabel(y_label)
    # Spike counts are integers
    if output == "counts":
        ax.yaxis.set_major_locator(
            MaxNLocator(integer=True, steps=[1, 2, 5, 10]))
    ax.set_xlabel(f"Time ({time_units.dimensionality.latex})")
    binarized = ", binary" if binary else ""
    ax.set_title(f"Time histogram ({output}{binarized}, bin size = "
                 f"{bin_size.magnitude:.4g} "
                 f"{bin_size.dimensionality.latex}, "
                 f"segment {segment_index}, n = {n_spike_trains})")

    fig.savefig("time_histogram.pdf", format="pdf")


def time_histogram(input_file, input_format, output_file, output_format,
                   bin_size, start_time, stop_time, output, binary,
                   visualization_plots, block_index, block_name,
                   segment_index, spike_train_index, action):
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

    # Compute the histogram using Elephant function
    histogram = elephant_time_histogram(
        spiketrains, bin_size=bin_size, t_start=start_time,
        t_stop=stop_time, output=output, binary=binary)

    # Elephant gives the rate in the inverse units of the bin size
    if output == "rate":
        histogram = histogram.rescale(pq.Hz)

    if visualization_plots:
        _plot_time_histogram(histogram, output, binary, bin_size,
                             spiketrains[0].units, segment_index,
                             len(spiketrains))

    # Prepare a Block to save the histogram
    new_block = prepare_data(block, analog_signal=[histogram],
                             action=action, segment_index=segment_index)

    # Save Block
    save_data(new_block, output_file, output_format=output_format,
              action=action, source_file=input_file,
              source_format=input_format)


if __name__ == "__main__":
    args = CLI.parse_args()
    time_histogram(**vars(args))
