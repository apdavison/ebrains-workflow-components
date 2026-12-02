#!/usr/bin/env python

import argparse
from pathlib import Path

import numpy as np
import quantities as pq
import matplotlib.pyplot as plt
import elephant
from utils import load_data, select_data


def freq_list(value):
    try:
        frequency = float(value)
        return np.atleast_1d([frequency])
    except ValueError:
        parts = value.split(":")

        start = float(parts[0]) if parts[0] else 0
        step = float(parts[2]) if len(parts) > 2 and parts[2] else 1.0
        stop = float(parts[1]) + step if len(parts) > 1 and parts[1] else step

        return np.arange(start, stop, step, dtype=float)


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
                 help="Generate visualization plots for each input signal. "
                      "It is averaged over channels.")
CLI.add_argument("--frequency", type=freq_list, required=True,
                 help="Center frequency of the Morlet wavelet in Hz")
CLI.add_argument("--n_cycles", type=float, required=True,
                 help="Size of the mother wavelet")
CLI.add_argument("--sampling_frequency", type=float, required=True,
                 help="Sampling rate of the input data in Hz. It is ignored "
                      "for Neo signals, which define their sampling rate")
CLI.add_argument("--zero_padding", action="store_true",
                 help="Extend the data length by padding zeros")
CLI.add_argument("--start_time", type=float, default=None,
                 help="Start time of the signal slice in seconds")
CLI.add_argument("--stop_time", type=float, default=None,
                 help="Stop time of the signal slice in seconds")


def _plot_wavelet_transform(input_signal,
                            wavelet_transform_signal,
                            signal_index,
                            frequency):
    wavelet_spectrum = np.abs(np.atleast_3d(wavelet_transform_signal))
    avg_wavelet_spectrum = np.nanmean(wavelet_spectrum, axis=1)

    fig, ax = plt.subplots(figsize=(10, 6))

    im = ax.pcolor(input_signal.times,
                   frequency,
                   np.transpose(avg_wavelet_spectrum),
                   cmap='cividis', shading='auto')
    fig.colorbar(im)

    time_units = input_signal.times.units.dimensionality
    ax.set_ylabel("Frequency [Hz]")
    ax.set_xlabel(f"Time [{time_units}]")
    ax.set_title(f"Wavelet Spectrum - Signal {signal_index}")

    fig.savefig(f"wavelet_spectrum_{signal_index}.pdf",
                format="pdf")


def _save_wavelet_transform(transformed_signals, output_file,
                            frequency):
    output_dir = output_file.parent
    if not output_dir.exists():
        output_dir.mkdir(parents=True)
    arrays = {str(i): array for i, array in enumerate(transformed_signals)}
    np.savez(**arrays, file=output_file, frequency=frequency)


def wavelet_transform(
    input_file,
    input_format,
    output_file,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    visualization_plots,
    frequency,
    n_cycles,
    sampling_frequency,
    zero_padding,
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

    # Select AnalogSignals according to CLI parameters
    signals = select_data(
        block, segment_index=segment_index, analog_signal_index=analog_signal_index
    )
    # To avoid using too much memory, slice the signals if a start or stop time
    # is provided. A bound that is not provided is not sliced.
    if start_time is not None or stop_time is not None:
        start, stop = (None if time is None else time * pq.s
                       for time in (start_time, stop_time))
        signals = [signal.time_slice(start, stop) for signal in signals]

    # Iterate over all loaded AnalogSignals
    transformed_signals = [
        # Transform using Elephant wavelet_transform function
        elephant.signal_processing.wavelet_transform(
            signal=signal,
            frequency=frequency,
            n_cycles=n_cycles,
            sampling_frequency=sampling_frequency,
            zero_padding=zero_padding,
        )
        for signal in signals
    ]

    # Save the wavelet coefficients to a pickle file
    _save_wavelet_transform(transformed_signals, output_file, frequency)

    # Plot visualization of the transformed signal
    if visualization_plots:
        for input_signal, wt_signal in zip(signals, transformed_signals):
            _plot_wavelet_transform(input_signal, wt_signal,
                                    analog_signal_index, frequency)


if __name__ == "__main__":
    args = CLI.parse_args()
    wavelet_transform(**vars(args))
