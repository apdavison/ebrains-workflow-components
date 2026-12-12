#!/usr/bin/env python

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
from elephant.spectral import welch_psd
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
                 help="Generate a visualization plot of the power spectrum "
                      "of each channel")
CLI.add_argument("--n_segments", type=int, required=True,
                 help="Number of segments. It is ignored if len_segment or "
                      "frequency_resolution is given")
CLI.add_argument("--len_segment", type=int, default=None,
                 help="Length of the segments in samples. It is ignored if "
                      "frequency_resolution is given")
CLI.add_argument("--frequency_resolution", type=quantity_arg, default=None,
                 help="Frequency resolution, which sets the length of the "
                      "segments")
CLI.add_argument("--overlap", type=float, required=True,
                 help="Overlap of consecutive segments, as a fraction of "
                      "their length")
CLI.add_argument("--window", type=str, required=True,
                 help="Window function, as a name accepted by "
                      "`scipy.signal.get_window`")
CLI.add_argument("--nfft", type=int, default=None,
                 help="Length of the FFT. If not given, it is the length of "
                      "the segments")
CLI.add_argument("--detrend", type=str, required=True,
                 choices=["constant", "linear"],
                 help="Detrending of each segment")
CLI.add_argument("--scaling", type=str, required=True,
                 choices=["density", "spectrum"],
                 help="'density' computes the power spectral density and "
                      "'spectrum' the power spectrum")
CLI.add_argument("--start_time", type=quantity_arg, default=None,
                 help="Start time of the signal slice")
CLI.add_argument("--stop_time", type=quantity_arg, default=None,
                 help="Stop time of the signal slice")


def _plot_welch_power_spectrum(frequencies, psd, scaling, segment_index,
                               signal_index):
    fig, ax = plt.subplots(figsize=(10, 6))

    for channel, channel_psd in enumerate(psd.magnitude):
        ax.semilogy(frequencies.magnitude, channel_psd,
                    label=f"Channel {channel}")
    ax.legend()

    # The 'spectrum' scaling gives the power spectrum instead of the density
    y_label = "Power" if scaling == "spectrum" else "Power spectral density"
    ax.set_xlabel(f"Frequency ({frequencies.dimensionality.latex})")
    ax.set_ylabel(f"{y_label} ({psd.dimensionality.latex})")

    # The frequencies are evenly spaced by the frequency resolution
    resolution = frequencies[1] - frequencies[0]
    ax.set_title(f"Welch power spectrum ({scaling}, Δf = "
                 f"{resolution.magnitude:.4g} "
                 f"{resolution.dimensionality.latex}, "
                 f"segment {segment_index}, signal {signal_index})")

    fig.savefig("welch_power_spectrum.pdf", format="pdf")


def welch_power_spectrum(
    input_file,
    input_format,
    output_file,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    visualization_plots,
    n_segments,
    len_segment,
    frequency_resolution,
    overlap,
    window,
    nfft,
    detrend,
    scaling,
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

    # Estimate the spectrum of each channel with Welch's method
    frequencies, psd = welch_psd(
        signal, n_segments=n_segments, len_segment=len_segment,
        frequency_resolution=frequency_resolution, overlap=overlap,
        window=window, nfft=nfft, detrend=detrend, scaling=scaling)

    # Save the frequencies in Hz, with one row of the PSD per channel
    save_arrays(output_file, frequencies=frequencies.rescale("Hz").magnitude,
                psd=psd.magnitude, psd_units=psd.units.dimensionality.string,
                segment_index=segment_index,
                analog_signal_index=analog_signal_index)

    if visualization_plots:
        _plot_welch_power_spectrum(frequencies, psd, scaling, segment_index,
                                   analog_signal_index)


if __name__ == "__main__":
    args = CLI.parse_args()
    welch_power_spectrum(**vars(args))
