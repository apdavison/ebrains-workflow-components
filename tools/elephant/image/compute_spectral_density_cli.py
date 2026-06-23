#!/usr/bin/env python
"""
Compute power spectral densities (PSDs) of Neo AnalogSignals.

This is the *compute* half of the spectral-density pair; rendering is done by
the separate ``plotting/plot_spectral_densities`` component, which consumes the
``.npz`` written here. Keeping them separate means the spectrum is a reusable
data product (re-plottable, diffable, feedable into further analysis) rather
than only a pixel buffer.

Selection follows the usual Neo-hierarchy conventions (block / segment /
analog-signal index, slice strings supported). For every selected
(segment, AnalogSignal) pair the per-channel PSD is computed and stored.

Two estimators are supported via ``--method``:

* ``welch``      -- Welch's method via ``elephant.spectral.welch_psd``.
* ``periodogram`` -- a plain ``|FFT|**2`` periodogram, reproducing the original
                    Showcase 3 computation (kept for validation).

Output format (``.npz``)
------------------------
A flat archive plus a JSON metadata sidecar:

* ``spectrum_<i>_freqs`` : 1-D array, positive frequencies in Hz.
* ``spectrum_<i>_psd``   : 2-D array, power per channel, shape (n_freqs, n_channels).
* ``metadata``           : JSON string (0-d array) describing the spectra::

      {
        "method": "welch",
        "spectra": [
          {"index": 0, "segment_index": 0, "segment_name": "b=0",
           "signal_name": "firing_rate_exc", "signal_units": "Hz",
           "freq_units": "Hz", "n_channels": 512},
          ...
        ]
      }

The plotting component groups spectra by ``segment_index`` (in file order) to
lay out one panel per segment, and colours traces by ``signal_name``.
"""

import argparse
import json
from pathlib import Path

import numpy as np

# Shared with the other elephant components. TODO: promote utils.py to a shared
# location / package rather than copying it into each image.
from utils import load_data, select_data, quantity_arg, _parse_slice


def _resolve_segment_indices(segment_index, n_segments):
    """Return the list of segment indices to process."""
    sel = _parse_slice(segment_index)
    if isinstance(sel, slice):
        return list(range(n_segments))[sel]
    return [sel]


def _compute_psd(signal, method, frequency_resolution):
    """
    Estimate the per-channel PSD of a single AnalogSignal.

    Returns
    -------
    freqs : np.ndarray
        Positive frequencies in Hz.
    psd : np.ndarray
        Power per channel, shape (n_freqs, n_channels).
    """
    if method == "periodogram":
        data = np.asarray(signal)  # (time, channels)
        n_times = data.shape[0]
        f_sampling = float(signal.sampling_rate.rescale("Hz").magnitude)
        frq = np.fft.fftfreq(n_times, 1.0 / f_sampling)
        power = np.abs(np.fft.fft(data, axis=0)) ** 2
        mask = frq > 0
        return frq[mask], power[mask]
    elif method == "welch":
        from elephant.spectral import welch_psd

        kwargs = {}
        if frequency_resolution is not None:
            kwargs["frequency_resolution"] = frequency_resolution
        freqs, psd = welch_psd(signal, **kwargs)
        freqs = np.asarray(freqs.rescale("Hz").magnitude)
        psd = np.asarray(psd).T  # (channels, freqs) -> (freqs, channels)
        mask = freqs > 0
        return freqs[mask], psd[mask]
    else:  # pragma: no cover - argparse restricts choices
        raise ValueError(f"Unknown method: {method}")


def compute_spectral_density(
    input_file,
    input_format,
    output_file,
    block_index,
    block_name,
    segment_index,
    analog_signal_index,
    method,
    frequency_resolution,
):
    block = load_data(
        input_file,
        input_format=input_format,
        block_index=block_index,
        block_name=block_name,
    )

    indices = _resolve_segment_indices(segment_index, len(block.segments))
    if not indices:
        raise ValueError("No segments selected for the given segment_index.")

    arrays = {}
    spectra_meta = []
    i = 0
    for seg_idx in indices:
        segment = block.segments[seg_idx]
        signals = select_data(
            block,
            segment_index=seg_idx,
            analog_signal_index=analog_signal_index,
        )
        if not signals:
            raise ValueError(f"No AnalogSignals selected in segment {seg_idx}.")

        for signal in signals:
            freqs, psd = _compute_psd(signal, method, frequency_resolution)
            arrays[f"spectrum_{i}_freqs"] = freqs
            arrays[f"spectrum_{i}_psd"] = psd
            spectra_meta.append({
                "index": i,
                "segment_index": int(seg_idx),
                "segment_name": segment.name or f"segment {seg_idx}",
                "signal_name": signal.name or f"signal {i}",
                "signal_units": str(signal.units.dimensionality),
                "freq_units": "Hz",
                "n_channels": int(psd.shape[1]),
            })
            i += 1

    metadata = {"method": method, "spectra": spectra_meta}
    arrays["metadata"] = np.array(json.dumps(metadata))

    output_file.parent.mkdir(parents=True, exist_ok=True)
    np.savez(output_file, **arrays)


def _build_parser():
    cli = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--input_file", type=Path, required=True,
                     help="Neo-readable file containing the input AnalogSignals")
    cli.add_argument("--input_format", type=str, default=None,
                     help="Neo IO class name (e.g. NixIO, NWBIO); inferred if omitted")
    cli.add_argument("--output_file", type=Path, required=True,
                     help="Path to the output .npz spectrum file")
    cli.add_argument("--block_index", type=int, default=0,
                     help="Index of the block to process (default: 0)")
    cli.add_argument("--block_name", type=str, default=None,
                     help="Name of the block to process (optional)")
    cli.add_argument("--segment_index", type=str, default="all",
                     help="Index/slice of segments to process (default: all)")
    cli.add_argument("--analog_signal_index", type=str, default="all",
                     help="Index/slice of AnalogSignals to process per segment (default: all)")
    cli.add_argument("--method", choices=["welch", "periodogram"], default="welch",
                     help="PSD estimator (default: welch)")
    cli.add_argument("--frequency_resolution", type=quantity_arg, default=None,
                     help="Frequency resolution for Welch PSD, e.g. '1 Hz'")
    return cli


if __name__ == "__main__":
    args = _build_parser().parse_args()
    compute_spectral_density(
        input_file=args.input_file,
        input_format=args.input_format,
        output_file=args.output_file,
        block_index=args.block_index,
        block_name=args.block_name,
        segment_index=args.segment_index,
        analog_signal_index=args.analog_signal_index,
        method=args.method,
        frequency_resolution=args.frequency_resolution,
    )
