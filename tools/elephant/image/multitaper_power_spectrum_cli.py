#!/usr/bin/env python

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
from elephant.spectral import multitaper_psd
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
                 help="Generate a visualization plot of the power spectral "
                      "density of each channel")
CLI.add_argument("--nw", type=float, required=True,
                 help="Time-halfbandwidth product, which sets the number of "
                      "tapers if num_tapers is not given. It is ignored if "
                      "peak_resolution is given")
CLI.add_argument("--num_tapers", type=int, default=None,
                 help="Number of tapers. It is ignored if peak_resolution is "
                      "given")
CLI.add_argument("--peak_resolution", type=quantity_arg, default=None,
                 help="Quantity of the spectral resolution, which sets nw "
                      "and the number of tapers")
CLI.add_argument("--start_time", type=quantity_arg, default=None,
                 help="Start time of the signal slice")
CLI.add_argument("--stop_time", type=quantity_arg, default=None,
                 help="Stop time of the signal slice")


def _plot_multitaper_power_spectrum(frequencies, psd, segment_index,
                                    signal_index):
    fig, ax = plt.subplots(figsize=(10, 6))

    for channel, channel_psd in enumerate(psd.magnitude):
        ax.semilogy(frequencies.magnitude, channel_psd,
                    label=f"Channel {channel}")
    ax.legend()

    ax.set_xlabel(f"Frequency ({frequencies.dimensionality.latex})")
    ax.set_ylabel(f"Power spectral density ({psd.dimensionality.latex})")

    # The frequencies are evenly spaced by the frequency resolution
    resolution = frequencies[1] - frequencies[0]
    ax.set_title(f"Multitaper power spectrum (Δf = "
                 f"{resolution.magnitude:.4g} "
                 f"{resolution.dimensionality.latex}, "
                 f"segment {segment_index}, signal {signal_index})")

    fig.savefig("multitaper_power_spectrum.pdf", format="pdf")


def multitaper_power_spectrum(
    input_file,
    input_format,
    output_file,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    visualization_plots,
    nw,
    num_tapers,
    peak_resolution,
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

    # Estimate the power spectral density of each channel
    frequencies, psd = multitaper_psd(
        signal, nw=nw, num_tapers=num_tapers,
        peak_resolution=peak_resolution)

    # Save the frequencies in Hz, with one row of the PSD per channel
    save_arrays(output_file, frequencies=frequencies.rescale("Hz").magnitude,
                psd=psd.magnitude, psd_units=psd.units.dimensionality.string,
                segment_index=segment_index,
                analog_signal_index=analog_signal_index)

    if visualization_plots:
        _plot_multitaper_power_spectrum(frequencies, psd, segment_index,
                                        analog_signal_index)


if __name__ == "__main__":
    args = CLI.parse_args()
    multitaper_power_spectrum(**vars(args))
