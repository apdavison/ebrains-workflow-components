#!/usr/bin/env python
"""
Plot power spectral densities (PSDs) from a precomputed spectrum file.

This is the *plot* half of the spectral-density pair; the PSDs themselves are
produced by the separate ``elephant/compute_spectral_density`` component, which
writes the ``.npz`` consumed here (see that component's docstring for the
format). This component does no numerics beyond reducing the per-channel PSD to
a mean +/- s.e.m. for display.

For each spectrum the mean +/- s.e.m. across channels is plotted on log-log
axes. Spectra are grouped by ``segment_index`` (in file order) to lay out one
panel per segment; within a panel, one trace is drawn per signal, coloured by
signal name (excitatory vs. inhibitory) to match the original SC3 figure.

Layout is driven by ``--segment_index``, selecting among the segments present
in the file:

* a single segment  -> a single-panel figure ("mode A");
* several / ``all``  -> one panel per segment side by side ("mode B").
"""

import argparse
import json
from collections import OrderedDict
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


# Colour palette keyed by signal role, chosen to match the original SC3 figure.
_LINE_COLOURS = {
    "exc": "SteelBlue",
    "inh": "darkred",
}
_FILL_COLOURS = {
    "exc": "DodgerBlue",
    "inh": "DarkSalmon",
}


def _parse_slice(slice_str):
    """Parse 'all' / 'start:stop:step' / int into a slice or int."""
    if isinstance(slice_str, int):
        return slice_str
    if slice_str == "all":
        return slice(None)
    parts = slice_str.split(":")
    if len(parts) == 1:
        return int(parts[0])
    start = int(parts[0]) if parts[0] else None
    stop = int(parts[1]) + 1 if len(parts) > 1 and parts[1] else None
    step = int(parts[2]) if len(parts) > 2 and parts[2] else None
    return slice(start, stop, step)


def _colour_for(signal_name, fallback_cycle, fill=False):
    """Pick a colour based on the signal name (exc/inh), else cycle."""
    name = (signal_name or "").lower()
    table = _FILL_COLOURS if fill else _LINE_COLOURS
    for key, colour in table.items():
        if key in name:
            return colour
    return next(fallback_cycle)


def _load_spectra(input_file):
    """Return (metadata dict, npz archive)."""
    npz = np.load(input_file, allow_pickle=True)
    metadata = json.loads(npz["metadata"].item())
    return metadata, npz


def _group_by_segment(spectra):
    """Group spectrum metadata entries by segment, preserving file order."""
    groups = OrderedDict()
    for spec in spectra:
        groups.setdefault(spec["segment_index"], []).append(spec)
    return groups


def _plot_panel(ax, panel_spectra, npz):
    """Overlay the mean +/- s.e.m. PSD for each spectrum in one segment."""
    fallback = iter(plt.rcParams["axes.prop_cycle"].by_key()["color"])
    for spec in panel_spectra:
        freqs = npz[f"spectrum_{spec['index']}_freqs"]
        psd = npz[f"spectrum_{spec['index']}_psd"]  # (n_freqs, n_channels)
        n_channels = psd.shape[1]
        mean = psd.mean(axis=1)
        sem = psd.std(axis=1) / np.sqrt(n_channels)

        name = spec["signal_name"]
        ax.loglog(freqs, mean, color=_colour_for(name, fallback), label=name)
        ax.fill_between(freqs, mean + sem, mean - sem,
                        color=_colour_for(name, fallback, fill=True), alpha=0.4)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Power")


def plot_spectral_densities(input_file, output_file, segment_index, title, ymin, ymax):
    metadata, npz = _load_spectra(input_file)
    groups = _group_by_segment(metadata["spectra"])

    # Select which segments (panels) to show, by position in the file.
    ordered = list(groups.items())
    sel = _parse_slice(segment_index)
    panels = ordered[sel] if isinstance(sel, slice) else [ordered[sel]]
    if not panels:
        raise ValueError("No segments selected for the given segment_index.")

    plt.rcParams.update({"font.size": 14})
    n = len(panels)
    fig, axes = plt.subplots(nrows=1, ncols=n, figsize=(6 * n, 4), squeeze=False)
    ylim = (ymin, ymax) if ymin is not None and ymax is not None else None

    for ax, (_seg_idx, panel_spectra) in zip(axes[0], panels):
        _plot_panel(ax, panel_spectra, npz)
        if ylim is not None:
            ax.set_ylim(*ylim)
        ax.legend()
        ax.set_title(panel_spectra[0]["segment_name"])

    if title:
        fig.suptitle(title)
    fig.tight_layout()

    output_file.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_file)


def _build_parser():
    cli = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--input_file", type=Path, required=True,
                     help="The .npz spectrum file from compute_spectral_density")
    cli.add_argument("--output_file", type=Path, required=True,
                     help="Path to the output image (format inferred from suffix)")
    cli.add_argument("--segment_index", type=str, default="all",
                     help="Index/slice of segments (panels) to show (default: all)")
    cli.add_argument("--title", type=str, default=None,
                     help="Overall figure title (optional)")
    cli.add_argument("--ymin", type=float, default=None,
                     help="Lower y-limit applied to every panel")
    cli.add_argument("--ymax", type=float, default=None,
                     help="Upper y-limit applied to every panel")
    return cli


if __name__ == "__main__":
    args = _build_parser().parse_args()
    plot_spectral_densities(
        input_file=args.input_file,
        output_file=args.output_file,
        segment_index=args.segment_index,
        title=args.title,
        ymin=args.ymin,
        ymax=args.ymax,
    )
