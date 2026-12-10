#!/usr/bin/env python

import argparse
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from elephant.statistics import isi, cv, cv2, lv, lvr
from utils import load_data, select_data, quantity_arg, parse_slice


# Axis labels of the available ISI variability measures
MEASURE_LABELS = {"cv": "CV", "cv2": "CV2", "lv": "LV", "lvr": "LvR"}


CLI = argparse.ArgumentParser(allow_abbrev=False)
CLI.add_argument("--input_file", type=Path, required=True,
                 help="Path with file with the input spike data")
CLI.add_argument("--input_format", type=str, default=None,
                 help="Format of the input data")
CLI.add_argument("--output_file", type=Path, required=True,
                 help="Path to the file where to write data")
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
CLI.add_argument("--start_time", type=quantity_arg, default=None,
                 help="Start time of the window of the spikes whose "
                      "intervals are measured. If not given, it is the "
                      "start time of the spike trains")
CLI.add_argument("--stop_time", type=quantity_arg, default=None,
                 help="Stop time of the window of the spikes whose "
                      "intervals are measured. If not given, it is the "
                      "stop time of the spike trains")
CLI.add_argument("--measures", nargs="+", choices=list(MEASURE_LABELS),
                 required=True,
                 help="ISI variability measures to compute")
CLI.add_argument("--lvr_refractory_period", type=quantity_arg, required=True,
                 help="Refractory period R of the LvR measure")
CLI.add_argument("--visualization_plots", action="store_true",
                 help="Write a PDF histogram of each measure over the "
                      "spike trains")


def _plot_spike_interval_statistics(measure, values, segment_index,
                                    lvr_refractory_period):
    fig, ax = plt.subplots(figsize=(6, 4))

    # Spike trains with too few ISIs have NaN values and are not counted
    counted = values[~np.isnan(values)]
    ax.hist(counted)

    label = MEASURE_LABELS[measure]
    if measure == "lvr":
        label = (f"{label} (R = {lvr_refractory_period.magnitude:.4g} "
                 f"{lvr_refractory_period.dimensionality})")
    ax.set_xlabel(label)
    ax.set_ylabel("Count")
    ax.set_title(f"ISI variability (segment {segment_index}, "
                 f"n = {len(counted)} of {len(values)})")

    fig.tight_layout()
    fig.savefig(f"spike_interval_statistics_{measure}.pdf", format="pdf")


def _save_spike_interval_statistics(results, output_file, segment_index,
                                    spike_train_indices):
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # The values of each measure follow the order of the spike train indices
    arrays = {**results, "spike_train_index": spike_train_indices,
              "segment_index": segment_index}

    # An open file keeps NumPy from appending the .npz suffix to its name
    with open(output_file, "wb") as f:
        np.savez(f, **arrays)


def spike_interval_statistics(
    input_file,
    input_format,
    output_file,
    block_index,
    block_name,
    segment_index,
    spike_train_index,
    start_time,
    stop_time,
    measures,
    lvr_refractory_period,
    visualization_plots,
):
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
        block, segment_index=segment_index, spike_train_index=spike_train_index
    )

    # The index of each selected SpikeTrain in its Segment, in the order of
    # the selection
    n_spike_trains = len(block.segments[segment_index].spiketrains)
    spike_train_indices = np.atleast_1d(
        np.arange(n_spike_trains)[spike_train_index])

    # Only the spikes between the start and stop times enter the measures
    spiketrains = [st.time_slice(start_time, stop_time) for st in spiketrains]

    # Each measure is a function of the ISIs of one spike train. All return
    # NaN for fewer than 2 ISIs, where `cv` alone would return 0.
    measure_functions = {
        "cv": lambda intervals: (
            cv(intervals) if len(intervals) > 1 else np.nan
        ),
        "cv2": lambda intervals: cv2(intervals, with_nan=True),
        "lv": lambda intervals: lv(intervals, with_nan=True),
        "lvr": lambda intervals: lvr(intervals, R=lvr_refractory_period,
                                     with_nan=True),
    }

    # Compute the requested measures for every selected spike train
    intervals = [isi(st) for st in spiketrains]
    results = {
        measure: np.array([measure_functions[measure](st_intervals)
                           for st_intervals in intervals], dtype=float)
        for measure in measures
    }

    # Save the computed measures to the output file
    _save_spike_interval_statistics(results, output_file, segment_index,
                                    spike_train_indices)

    # Plot the histogram of each measure in its own file
    if visualization_plots:
        for measure, values in results.items():
            _plot_spike_interval_statistics(measure, values, segment_index,
                                            lvr_refractory_period)


if __name__ == "__main__":
    args = CLI.parse_args()
    spike_interval_statistics(**vars(args))
