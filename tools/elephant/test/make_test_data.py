"""
Write the sample data of the Elephant test workflow, `lfp_spikes.nix`.

Run it inside the Elephant image, which provides Neo:

    docker run --rm -u "$(id -u):$(id -g)" -v "$PWD:/test" -w /test \
        --entrypoint python <elephant image> make_test_data.py
"""

from pathlib import Path

import neo
import numpy as np
import quantities as pq

DURATION = 2 * pq.s
SAMPLING_RATE = 1 * pq.kHz
FIRING_RATES = [5, 10, 20, 40, 80] * pq.Hz


def make_block(seed=0):
    """
    Create a Block with one Segment of synthetic LFP channels and spike
    trains.

    Parameters
    ----------
    seed : int
        Seed of the random number generator of the noise and the spike
        times.

    Returns
    -------
    neo.Block
        The Block. Its Segment holds one AnalogSignal with three channels, a
        5 Hz sine, the same sine delayed by 25 ms and a 40 Hz sine, each of
        1 mV amplitude with Gaussian noise of 0.2 mV standard deviation. The
        Segment also holds one Poisson SpikeTrain per rate of
        `FIRING_RATES`.
    """
    rng = np.random.default_rng(seed)
    n_samples = int((DURATION * SAMPLING_RATE).simplified)
    t = np.arange(n_samples) / SAMPLING_RATE.rescale(pq.Hz).magnitude
    channels = np.stack([np.sin(2 * np.pi * 5 * t),
                         np.sin(2 * np.pi * 5 * (t - 0.025)),
                         np.sin(2 * np.pi * 40 * t)], axis=1)
    channels += 0.2 * rng.standard_normal(channels.shape)

    segment = neo.Segment(name="trial")
    segment.analogsignals.append(neo.AnalogSignal(
        channels, units="mV", sampling_rate=SAMPLING_RATE, name="lfp"))
    # The spike count of each train is its expected count in the duration
    for rate in FIRING_RATES:
        n_spikes = int((rate * DURATION).simplified)
        times = np.sort(rng.uniform(0, DURATION.magnitude, n_spikes))
        segment.spiketrains.append(neo.SpikeTrain(
            times, units=DURATION.units, t_stop=DURATION,
            name=f"unit {rate.magnitude:g} Hz"))

    block = neo.Block(name="elephant test")
    block.segments.append(segment)
    return block


if __name__ == "__main__":
    output_file = Path(__file__).resolve().parent / "lfp_spikes.nix"
    with neo.NixIO(str(output_file), mode="ow") as io:
        io.write_block(make_block())
