"""
Write the sample data of the Cobrawap test workflow, `synthetic_waves.nix`.

The script simulates the signals of a square grid of channels, such as the
pixels of a wide-field calcium imaging recording. Planar waves cross the grid
at irregular intervals, each in one of a few directions. When a wave passes, a
channel shows a calcium-like transient. The transients add to a baseline that
is bright inside a circular field of view and dark outside, to a slow linear
drift, and to Gaussian noise.

The output has the annotations that the Cobrawap blocks read, as the data
entry stage of Cobrawap writes them. The first step of the test workflow,
`make_test_data.cwl`, runs the script inside the Cobrawap image, which provides
Neo, and the file is written to the working directory.
"""

from pathlib import Path

import neo
import numpy as np
import quantities as pq

SAMPLING_RATE = 25 * pq.Hz
SPATIAL_SCALE = 0.05 * pq.mm

# Settings of the simulation. Times are in seconds, distances in mm.
SETTINGS = {
    "grid_size": 24,
    "duration": 30,
    "wave_interval": 1.5,
    "interval_jitter": 0.3,
    "velocity": 2,
    "directions": [0, 120, 240],
    "rise_time": 0.05,
    "decay_time": 0.4,
    "amplitude": 0.3,
    "drift": 0.2,
    "noise": 0.02,
    "seed": 0,
}


def simulate_waves(sampling_rate, spatial_scale, grid_size, duration,
                   wave_interval, interval_jitter, velocity, directions,
                   rise_time, decay_time, amplitude, drift, noise, seed):
    """
    Simulate the signals of a grid of channels crossed by planar waves.

    Parameters
    ----------
    sampling_rate : float
        Sampling rate of the signals, in Hz.
    spatial_scale : float
        Distance between neighboring channels, in mm.
    grid_size : int
        Number of channels along each side of the square grid.
    duration : float
        Duration of the signals, in s.
    wave_interval : float
        Mean interval between the onsets of consecutive waves, in s.
    interval_jitter : float
        Standard deviation of the interval between waves, in s.
    velocity : float
        Propagation velocity of the waves, in mm/s.
    directions : list of float
        Directions of propagation, in degrees counterclockwise from the
        x axis. Consecutive waves cycle through the directions.
    rise_time : float
        Rise time constant of the transients, in s.
    decay_time : float
        Decay time constant of the transients, in s.
    amplitude : float
        Peak amplitude of a transient, relative to the baseline.
    drift : float
        Relative change of the baseline over the whole duration.
    noise : float
        Standard deviation of the Gaussian noise, relative to the maximum
        baseline.
    seed : int
        Seed of the random number generator.

    Returns
    -------
    signals : numpy.ndarray
        Signals with the shape (samples, channels).
    x_coords, y_coords : numpy.ndarray
        Grid coordinates of the channels.
    """
    rng = np.random.default_rng(seed)
    times = np.arange(int(duration * sampling_rate)) / sampling_rate
    y_coords, x_coords = np.divmod(np.arange(grid_size**2), grid_size)

    # Bright circular field of view, with a dark border outside
    center = (grid_size - 1) / 2
    radius = np.hypot(x_coords - center, y_coords - center) / center
    baseline = np.where(radius <= 1, 1 - 0.3 * radius**2, 0.2)

    # Transients: the time at which each wave reaches each channel depends on
    # the projection of the channel position onto the direction of the wave
    positions = np.stack([x_coords - center, y_coords - center], axis=1)
    positions = positions * spatial_scale
    num_waves = int(duration / wave_interval)
    intervals = wave_interval + interval_jitter * rng.standard_normal(
        num_waves)
    onsets = 0.5 + np.cumsum(np.clip(intervals, wave_interval / 2, None))
    transients = np.zeros((times.size, grid_size**2))
    for wave, onset in enumerate(onsets):
        angle = np.deg2rad(directions[wave % len(directions)])
        unit = np.array([np.cos(angle), np.sin(angle)])
        delay = times[:, None] - onset - positions @ unit / velocity
        delay = np.clip(delay, 0, None)
        transients += (np.exp(-delay / decay_time)
                       - np.exp(-delay / rise_time))
    transients *= amplitude / transients.max()

    trend = 1 + drift * times[:, None] / duration
    signals = baseline * trend * (1 + transients)
    signals += noise * rng.standard_normal(signals.shape)
    return signals, x_coords, y_coords


if __name__ == "__main__":
    signals, x_coords, y_coords = simulate_waves(
        SAMPLING_RATE.magnitude, SPATIAL_SCALE.magnitude, **SETTINGS)

    asig = neo.AnalogSignal(
        signals, units="dimensionless", sampling_rate=SAMPLING_RATE,
        name="Synthetic waves",
        description=f"Synthetic planar waves ({Path(__file__).name}). ",
        array_annotations={"x_coords": x_coords, "y_coords": y_coords})
    asig.annotations.update(
        experimental_lab="synthetic",
        spatial_scale=SPATIAL_SCALE,
        orientation_top="ventral",
        orientation_right="lateral",
        simulation=str(SETTINGS))

    segment = neo.Segment(name="Segment 1")
    segment.analogsignals.append(asig)
    block = neo.Block(name="synthetic_waves")
    block.segments.append(segment)

    output_file = Path("synthetic_waves.nix")
    with neo.NixIO(str(output_file), mode="ow") as io:
        io.write_block(block)
