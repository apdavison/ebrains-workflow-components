#!/usr/bin/env python3
"""
Run a single TVB-AdEx mouse (512-region) simulation and write Neo/NIX output.

This is the standardised-output, single-condition simulation component for the
mouse TVB-AdEx model. Two deliberate design choices:

1. It runs ONE simulation for ONE value of the swept parameter (``--b_e``),
   rather than looping over a list of b-values internally. The parameter sweep
   is expected to be a ``scatter`` at the workflow level, with the per-condition
   results gathered (see the ``neo/merge_blocks`` component) into a single
   multi-segment file before plotting.

2. It emits a standard Neo Block written as NIX, instead of the bespoke
   ``result_b_<bval>/step_*.npy`` folder format:
     * one Segment (named after the condition, e.g. ``b_e=60``);
     * one AnalogSignal per exported model variable, named by role
       (firing_rate_exc/inh, adaptation_exc/inh), in physical units, with
       channels = brain regions;
     * the full TVB ``parameter.json`` stashed in the Block annotations for
       provenance (no ModelVersion link yet).

Model, connectivity (mouse 512-region) and the spontaneous-activity protocol
are baked into the image; only experiment-level parameters are exposed.

The model/connectivity code (``Zerlaut.py``, ``nuu_tools_simulation.py``,
``nuu_parameter_Mouse_512.py``, ``Connectivity_nuria_v1.h5``) is vendored from
the SC3 mouse TVB-AdEx model of L. Kusch & N. Tort-Colet; see README.md.
"""

import argparse
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import quantities as pq
import neo
from neo import NixIO

from nuu_parameter_Mouse_512 import Parameter
import nuu_tools_simulation as tools


# Which model variables to export, in what role-name, scale and units.
# Firing rates are returned by the model in kHz -> scale to Hz.
EXPORT_SPECS = [
    # model_var, signal_name,        scale, units
    ("E",   "firing_rate_exc", 1e3, "Hz"),
    ("I",   "firing_rate_inh", 1e3, "Hz"),
    ("W_e", "adaptation_exc",  1.0, "nA"),
    ("W_i", "adaptation_inh",  1.0, "nA"),
]

# Spontaneous-activity protocol, baked in as in the original SC3 workflow.
_IEXT_DEFAULT = 0.000315  # external input
_STIMVAL = 0              # stimulus strength (0 => spontaneous activity)
_STIMDUR = 50             # ms
_STIM_REGION = 260        # right barrel field, S1 (inert while _STIMVAL == 0)


def _build_block(output_arrays, times_ms, voi, b_e, label, param_json, export_specs):
    """Assemble a Neo Block from the simulation result arrays."""
    times_ms = np.asarray(times_ms, dtype=float)
    sampling_period = float(times_ms[1] - times_ms[0]) * pq.ms
    t_start = float(times_ms[0]) * pq.ms
    name_to_index = {name: i for i, name in enumerate(voi)}

    block = neo.Block(name=label,
                      description="TVB-AdEx mouse 512-region simulation")
    block.annotate(model="tvb-adex-mouse512", b_e=float(b_e),
                   simulation_parameters=param_json)
    segment = neo.Segment(name=label)
    segment.annotate(b_e=float(b_e))
    block.segments.append(segment)

    for model_var, signal_name, scale, units in export_specs:
        if model_var not in name_to_index:
            continue  # e.g. covariances absent for the first-order model
        data = output_arrays[:, name_to_index[model_var], :] * scale  # [T, regions]
        signal = neo.AnalogSignal(
            data, units=units,
            sampling_period=sampling_period, t_start=t_start,
            name=signal_name,
        )
        signal.annotate(model_variable=model_var)
        segment.analogsignals.append(signal)

    return block


def simulate(b_e, run_sim, output_file, seed, external_input, label, variables):
    run_sim = float(run_sim)
    if label is None:
        label = f"b_e={b_e}"
    if variables is not None:
        wanted = {v.strip() for v in variables.split(",")}
        export = [spec for spec in EXPORT_SPECS if spec[0] in wanted]
    else:
        export = EXPORT_SPECS

    parameters = Parameter()
    parameters.parameter_model["b_e"] = float(b_e)
    parameters.parameter_model["external_input_ex_ex"] = external_input
    parameters.parameter_model["external_input_in_ex"] = external_input

    workdir = tempfile.mkdtemp(prefix="tvb_")
    synch_dir = os.path.join(workdir, "synch") + "/"
    result_dir = os.path.join(workdir, "result") + "/"
    os.makedirs(synch_dir, exist_ok=True)
    os.makedirs(result_dir, exist_ok=True)

    # First init (no stimulus) to obtain the node count for the weight vector.
    parameters.parameter_simulation["path_result"] = synch_dir
    simulator = tools.init(parameters.parameter_simulation,
                           parameters.parameter_model,
                           parameters.parameter_connection_between_region,
                           parameters.parameter_coupling,
                           parameters.parameter_integrator,
                           parameters.parameter_monitor,
                           my_seed=seed)

    weight = list(np.zeros(simulator.number_of_nodes))
    weight[_STIM_REGION] = _STIMVAL
    parameters.parameter_stimulus["tau"] = _STIMDUR
    parameters.parameter_stimulus["T"] = 1e9
    parameters.parameter_stimulus["weights"] = weight
    parameters.parameter_stimulus["variables"] = [0]
    parameters.parameter_stimulus["onset"] = 0.5 * run_sim  # inert (stimval=0)

    # Re-init with the (inert) stimulus and run the actual simulation.
    parameters.parameter_simulation["path_result"] = result_dir
    simulator = tools.init(parameters.parameter_simulation,
                           parameters.parameter_model,
                           parameters.parameter_connection_between_region,
                           parameters.parameter_coupling,
                           parameters.parameter_integrator,
                           parameters.parameter_monitor,
                           parameter_stimulation=parameters.parameter_stimulus,
                           my_seed=seed)
    tools.run_simulation(simulator, run_sim,
                         parameters.parameter_simulation,
                         parameters.parameter_monitor)

    # Read back the full time series and convert to Neo.
    output = tools.get_result(result_dir, 0, run_sim)
    times_ms = output[0][0]
    data = np.asarray(output[0][1], dtype=float)  # [T, n_voi, n_regions]
    voi = list(simulator.model.variables_of_interest)

    with open(os.path.join(result_dir, "parameter.json")) as f:
        param_json = f.read()

    block = _build_block(data, times_ms, voi, b_e, label, param_json, export)

    output_file = Path(output_file)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with NixIO(filename=str(output_file), mode="ow") as io:
        io.write_block(block)


def _build_parser():
    cli = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--b_e", type=float, required=True,
                     help="Excitatory spike-triggered adaptation (pA); the swept parameter")
    cli.add_argument("--run_sim", type=float, required=True,
                     help="Total simulation length in ms")
    cli.add_argument("--output_file", type=Path, required=True,
                     help="Path to the output NIX file (.nix)")
    cli.add_argument("--seed", type=int, default=10,
                     help="Random seed (default: 10)")
    cli.add_argument("--external_input", type=float, default=_IEXT_DEFAULT,
                     help=f"External input Iext (default: {_IEXT_DEFAULT})")
    cli.add_argument("--label", type=str, default=None,
                     help="Segment/condition name (default: 'b_e=<value>')")
    cli.add_argument("--variables", type=str, default=None,
                     help="Comma-separated model variables to export (default: E,I,W_e,W_i)")
    return cli


if __name__ == "__main__":
    args = _build_parser().parse_args()
    simulate(
        b_e=args.b_e,
        run_sim=args.run_sim,
        output_file=args.output_file,
        seed=args.seed,
        external_input=args.external_input,
        label=args.label,
        variables=args.variables,
    )
