#!/usr/bin/env python

import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from elephant.signal_processing import (
    cross_correlation_function as elephant_cross_correlation_function)
from utils import load_data, select_data, quantity_arg, save_arrays


CLI = argparse.ArgumentParser(allow_abbrev=False)
CLI.add_argument("--input_file", type=Path, required=True,
                 help="path with file with the input data")
CLI.add_argument("--input_format", type=str, default=None,
                 help="format of the input data")
CLI.add_argument("--output_file", type=Path, required=True,
                 help="path to the file where to write data")
CLI.add_argument("--block_index", type=int, default=None,
                 help="Index of the block to process. If neither the index "
                      "nor the name is given, the first block is processed")
CLI.add_argument("--block_name", type=str, default=None,
                 help="Name of the block to process")
CLI.add_argument("--segment_index", type=int, required=True,
                 help="Index of the segment to process")
CLI.add_argument("--analog_signal_index", type=int, required=True,
                 help="Index of the analog signal to process")
CLI.add_argument("--visualization_plots", action="store_true",
                 help="Generate a visualization plot of the "
                      "cross-correlation function of each channel pair")
# Each pair is given as 'i,j', and parsed to the list [i, j]
CLI.add_argument("--channel_pairs", nargs="+", default=None,
                 type=lambda pair: [int(index) for index in pair.split(",")],
                 help="Pairs of channel indexes of the signal, each as "
                      "'i,j' (e.g., '0,1 0,2'). If not given, every pair of "
                      "distinct channels is used")
CLI.add_argument("--hilbert_envelope", action="store_true",
                 help="Return the Hilbert envelope of the cross-correlation "
                      "function instead of the function itself")
CLI.add_argument("--n_lags", type=int, default=None,
                 help="Number of lags in each direction. If not given, the "
                      "lags span the full length of the signal")
CLI.add_argument("--scaleopt", type=str, required=True,
                 choices=["none", "biased", "unbiased", "normalized",
                          "coeff"],
                 help="Normalization of the cross-correlation function")
CLI.add_argument("--start_time", type=quantity_arg, default=None,
                 help="Start time of the signal slice")
CLI.add_argument("--stop_time", type=quantity_arg, default=None,
                 help="Stop time of the signal slice")


def _plot_cross_correlation_function(lags, ccf, channel_pairs, scaleopt,
                                     hilbert_envelope, segment_index,
                                     signal_index):
    fig, ax = plt.subplots(figsize=(10, 6))

    for channel_ccf, (i, j) in zip(ccf.magnitude.T, channel_pairs):
        ax.plot(lags.magnitude, channel_ccf, label=f"Channels {i}-{j}")
    ax.legend()

    ax.set_xlabel(f"Time lag ({lags.dimensionality.latex})")
    ax.set_ylabel("Cross-correlation envelope" if hilbert_envelope
                  else "Cross-correlation")
    envelope = ", Hilbert envelope" if hilbert_envelope else ""
    ax.set_title(f"Cross-correlation function ({scaleopt}{envelope}, "
                 f"segment {segment_index}, signal {signal_index})")

    fig.savefig("cross_correlation_function.pdf", format="pdf")


def cross_correlation_function(
    input_file,
    input_format,
    output_file,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    visualization_plots,
    channel_pairs,
    hilbert_envelope,
    n_lags,
    scaleopt,
    start_time,
    stop_time,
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

    # A bound that is not provided is not sliced
    if start_time is not None or stop_time is not None:
        signal = signal.time_slice(start_time, stop_time)

    if channel_pairs is None:
        channel_pairs = list(combinations(range(signal.shape[1]), 2))

    # Compute the cross-correlation function using Elephant function. It
    # has one channel per pair.
    ccf = elephant_cross_correlation_function(
        signal, channel_pairs, hilbert_envelope=hilbert_envelope,
        n_lags=n_lags, scaleopt=scaleopt)

    # The zero lag is the center sample of the result. The times of the
    # result are not the lags, as Elephant keeps the start time of the full
    # range of lags when `n_lags` is given.
    lags = ((np.arange(ccf.shape[0]) - ccf.shape[0] // 2)
            * signal.sampling_period).rescale(signal.times.units)

    # Save the time lags in seconds, with one column per pair
    save_arrays(output_file, lags=lags.rescale("s").magnitude,
                cross_correlation=ccf.magnitude,
                channel_pairs=np.array(channel_pairs),
                segment_index=segment_index,
                analog_signal_index=analog_signal_index)

    if visualization_plots:
        _plot_cross_correlation_function(lags, ccf, channel_pairs, scaleopt,
                                         hilbert_envelope, segment_index,
                                         analog_signal_index)


if __name__ == "__main__":
    args = CLI.parse_args()
    cross_correlation_function(**vars(args))
