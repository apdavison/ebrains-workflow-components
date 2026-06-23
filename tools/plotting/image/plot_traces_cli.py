#!/usr/bin/env python
"""
Plot time-series traces of Neo AnalogSignals.

Unlike the spectral-density pair, traces need no analysis step: the signals are
already the data product, so this component reads Neo directly (NIX/NWB) and
renders them.

The figure is a grid:

* columns -> segments (conditions), selected with ``--segment_index``;
* rows    -> distinct signal *units*. Signals sharing a unit are overlaid in the
             same row (so e.g. excitatory and inhibitory firing rates, both in
             Hz, share a panel, while adaptation in nA gets its own row).
             This reproduces the original Showcase 3 traces figure without
             hard-coding which signals go where.

Traces are coloured by signal name (excitatory / inhibitory / adaptation) to
match the original figure; otherwise the default colour cycle is used. Panel
titles (top row) come from each segment's ``name``; y-axis labels are the row's
units.
"""

import argparse
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.lines as mlines

# Shared with the elephant components. TODO: promote utils.py to a shared
# location / package rather than copying it into each image.
from utils import load_data, select_data, _parse_slice


# Colour palette keyed by signal role, chosen to match the original SC3 figure.
# Order matters: "adapt" is checked before "exc"/"inh" so that a signal named
# e.g. "adaptation_exc" is coloured as adaptation rather than excitatory.
_LINE_COLOURS = {
    "adapt": "goldenrod",
    "exc": "SteelBlue",
    "inh": "darkred",
}


def _resolve_segment_indices(segment_index, n_segments):
    """Return the list of segment indices to plot (one column each)."""
    sel = _parse_slice(segment_index)
    if isinstance(sel, slice):
        return list(range(n_segments))[sel]
    return [sel]


def _colour_for(signal_name, fallback_cycle):
    """Pick a colour based on the signal name (exc/inh/adapt), else cycle."""
    name = (signal_name or "").lower()
    for key, colour in _LINE_COLOURS.items():
        if key in name:
            return colour
    return next(fallback_cycle)


def _plot_panel(ax, signals, channel_sel):
    """Overlay one or more AnalogSignals (channel subset) onto ax.

    Returns one legend handle per signal (a multi-channel signal is drawn as
    many lines but contributes a single legend entry).
    """
    fallback = iter(plt.rcParams["axes.prop_cycle"].by_key()["color"])
    handles = []
    for signal in signals:
        data = np.asarray(signal)[:, channel_sel]
        times = signal.times.rescale("s").magnitude
        colour = _colour_for(signal.name, fallback)
        ax.plot(times, data, color=colour, linewidth=0.8)
        handles.append(mlines.Line2D([], [], color=colour,
                                     label=signal.name or "signal"))
    return handles


def plot_traces(
    input_file,
    input_format,
    output_file,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    channel_index,
    start_time,
    stop_time,
    title,
):
    block = load_data(
        input_file,
        input_format=input_format,
        block_index=block_index,
        block_name=block_name,
    )

    seg_indices = _resolve_segment_indices(segment_index, len(block.segments))
    if not seg_indices:
        raise ValueError("No segments selected for the given segment_index.")
    channel_sel = _parse_slice(channel_index)

    # Gather selected signals per segment and the row order (distinct units).
    seg_signals = {}
    unit_order = []
    for seg_idx in seg_indices:
        signals = select_data(
            block,
            segment_index=seg_idx,
            analog_signal_index=analog_signal_index,
        )
        if not signals:
            raise ValueError(f"No AnalogSignals selected in segment {seg_idx}.")
        seg_signals[seg_idx] = signals
        for signal in signals:
            unit = str(signal.units.dimensionality)
            if unit not in unit_order:
                unit_order.append(unit)

    plt.rcParams.update({"font.size": 14})
    nrows, ncols = len(unit_order), len(seg_indices)
    fig, axes = plt.subplots(nrows=nrows, ncols=ncols,
                             figsize=(6 * ncols, 3 * nrows), squeeze=False)
    xlim = (start_time, stop_time) if start_time is not None and stop_time is not None else None

    for col, seg_idx in enumerate(seg_indices):
        signals = seg_signals[seg_idx]
        seg_name = block.segments[seg_idx].name or f"segment {seg_idx}"
        for row, unit in enumerate(unit_order):
            ax = axes[row][col]
            panel = [s for s in signals if str(s.units.dimensionality) == unit]
            handles = _plot_panel(ax, panel, channel_sel)

            ax.set_ylabel(unit)
            if xlim is not None:
                ax.set_xlim(*xlim)
            if len(handles) > 1:
                ax.legend(handles=handles, loc="best")
            if row == 0:
                ax.set_title(seg_name)
            if row == nrows - 1:
                ax.set_xlabel("Time (s)")

    if title:
        fig.suptitle(title)
    fig.tight_layout()

    output_file.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_file)


def _build_parser():
    cli = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--input_file", type=Path, required=True,
                     help="Neo-readable file containing the input AnalogSignals")
    cli.add_argument("--input_format", type=str, default=None,
                     help="Neo IO class name (e.g. NixIO, NWBIO); inferred if omitted")
    cli.add_argument("--output_file", type=Path, required=True,
                     help="Path to the output image (format inferred from suffix)")
    cli.add_argument("--block_index", type=int, default=0,
                     help="Index of the block to process (default: 0)")
    cli.add_argument("--block_name", type=str, default=None,
                     help="Name of the block to process (optional)")
    cli.add_argument("--segment_index", type=str, default="all",
                     help="Index/slice of segments (conditions); one column each (default: all)")
    cli.add_argument("--analog_signal_index", type=str, default="all",
                     help="Index/slice of AnalogSignals to plot (default: all)")
    cli.add_argument("--channel_index", type=str, default="all",
                     help="Index/slice of channels to plot within each signal (default: all)")
    cli.add_argument("--start_time", type=float, default=None,
                     help="Start of the displayed time window in seconds (x-axis lower limit)")
    cli.add_argument("--stop_time", type=float, default=None,
                     help="End of the displayed time window in seconds (x-axis upper limit)")
    cli.add_argument("--title", type=str, default=None,
                     help="Overall figure title (optional)")
    return cli


if __name__ == "__main__":
    args = _build_parser().parse_args()
    plot_traces(
        input_file=args.input_file,
        input_format=args.input_format,
        output_file=args.output_file,
        block_index=args.block_index,
        block_name=args.block_name,
        segment_index=args.segment_index,
        analog_signal_index=args.analog_signal_index,
        channel_index=args.channel_index,
        start_time=args.start_time,
        stop_time=args.stop_time,
        title=args.title,
    )
