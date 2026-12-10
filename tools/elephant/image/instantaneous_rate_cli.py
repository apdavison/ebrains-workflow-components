#!/usr/bin/env python

import argparse
from pathlib import Path

import numpy as np
import quantities as pq
from elephant.statistics import (
    instantaneous_rate as elephant_instantaneous_rate)
from elephant import kernels
from utils import (load_data, save_data, prepare_data, select_data,
                   quantity_arg, parse_slice)
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator


# Mapping of the kernels available in Elephant, without the abstract base
# classes that cannot evaluate a rate
KERNELS = {kernel.__name__: kernel for kernel in kernels.__dict__.values()
           if isinstance(kernel, type) and issubclass(kernel, kernels.Kernel)
           and kernel not in (kernels.Kernel, kernels.SymmetricKernel)}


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
CLI.add_argument("--sampling_period", type=quantity_arg, required=True,
                 help="Time stamp resolution of the spike times.")
CLI.add_argument("--kernel", type=str, required=True,
                 choices=["auto", *KERNELS],
                 help="Name of an Elephant kernel, or 'auto' to estimate "
                      "the optimal Gaussian kernel of a single spike train")
CLI.add_argument("--kernel_sigma", type=quantity_arg, default=None,
                 help="Standard deviation of the kernel, required unless "
                      "the kernel is 'auto'")
CLI.add_argument("--cutoff", type=float, required=True,
                 help="This factor determines the cutoff of the probability "
                      "distribution of the kernel")
CLI.add_argument("--start_time", type=quantity_arg, default=None,
                 help="Start time of the interval used to compute the "
                      "firing rate.")
CLI.add_argument("--stop_time", type=quantity_arg, default=None,
                 help="End time of the interval used to compute the firing "
                      "rate. If not given, it is the stop time of the spike "
                      "trains.")
CLI.add_argument("--trim", action="store_true",
                 help="Return only the region of complete overlap with the "
                      "kernel, instead of reducing the output back to the "
                      "original size, to account for the asymmetry of a "
                      "kernel")
CLI.add_argument("--center_kernel", action="store_true",
                 help="Center the kernel on each spike")
CLI.add_argument("--border_correction", action="store_true",
                 help="Apply a border correction to prevent underestimating "
                      "firing rates at the borders")
CLI.add_argument("--pool_spike_trains", action="store_true",
                 help="Calculate the firing rate averaged over the spike "
                      "trains")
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
CLI.add_argument("--visualization_plots", action="store_true",
                 help="Write a PDF plot of the rate of each channel over time")


def _plot_instantaneous_rate(rates, kernel_name, time_units,
                             spike_train_indices, pool_spike_trains):
    fig, ax = plt.subplots(figsize=(10, 6))

    # The bin edges of the time axis close with the stop time of the rates
    times = rates.times.rescale(time_units).magnitude
    time_edges = np.append(times, rates.t_stop.rescale(time_units).magnitude)

    # Each row is one channel of the rates, centered on its integer index
    channel_edges = np.arange(rates.shape[1] + 1) - 0.5
    mesh = ax.pcolormesh(time_edges, channel_edges, rates.magnitude.T)

    # Each tick shows the index of the spike train in its segment, followed
    # by the channel of the rates
    n_channels = rates.shape[1]
    channels = [int(channel) for channel in
                MaxNLocator(integer=True, min_n_ticks=1).tick_values(
                    0, n_channels - 1)
                if 0 <= channel < n_channels]
    labels = ["pooled"] if pool_spike_trains else spike_train_indices
    ax.set_yticks(channels,
                  labels=[f"{labels[channel]} ({channel})"
                          for channel in channels])
    colorbar = fig.colorbar(mesh, ax=ax)
    colorbar.set_label(f"Firing rate ({rates.units.dimensionality})")

    ax.set_xlabel(f"Time ({time_units.dimensionality})")
    ax.set_ylabel("Spike train index (channel)")
    # Elephant annotates the rates with the sigma of the kernel, which is
    # estimated for the 'auto' kernel
    sigma = quantity_arg(rates.annotations["kernel"]["sigma"])
    ax.set_title(f"Instantaneous firing rate ({kernel_name}, "
                 f"σ = {sigma.magnitude:.4g} {sigma.dimensionality})")

    fig.savefig("instantaneous_firing_rate.pdf", format="pdf")


def instantaneous_rate(input_file, input_format, output_file, output_format,
                       sampling_period, kernel, kernel_sigma, cutoff,
                       start_time, stop_time,
                       trim, center_kernel, border_correction,
                       pool_spike_trains, block_index, block_name,
                       segment_index, spike_train_index, action,
                       visualization_plots):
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

    # Build the named kernel. 'auto' is passed on to Elephant, which can
    # estimate it only for a single spike train.
    rate_kernel = (kernel if kernel == "auto"
                   else KERNELS[kernel](kernel_sigma))

    # Estimate rate using Elephant function
    estimated_rate = elephant_instantaneous_rate(
        spiketrains=spiketrains, sampling_period=sampling_period,
        kernel=rate_kernel, cutoff=cutoff, t_start=start_time,
        t_stop=stop_time, trim=trim, center_kernel=center_kernel,
        border_correction=border_correction,
        pool_spike_trains=pool_spike_trains)

    # Plot the visualization
    if visualization_plots:
        # The index of each selected SpikeTrain in its Segment, in the order
        # of the channels of the rates
        n_spike_trains = len(block.segments[segment_index].spiketrains)
        spike_train_indices = np.atleast_1d(
            np.arange(n_spike_trains)[spike_train_index])
        _plot_instantaneous_rate(estimated_rate, kernel,
                                 spiketrains[0].units, spike_train_indices,
                                 pool_spike_trains)

    new_block = prepare_data(block, analog_signal=[estimated_rate],
                             action=action, segment_index=segment_index)

    save_data(new_block, output_file, output_format=output_format,
              action=action, source_file=input_file,
              source_format=input_format)


if __name__ == "__main__":
    args = CLI.parse_args()
    instantaneous_rate(**vars(args))
