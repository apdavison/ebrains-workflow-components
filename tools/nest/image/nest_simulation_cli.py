#!/usr/bin/env python

from pathlib import Path
from functools import reduce
from collections import defaultdict
import json
import argparse
import re
import nest


CLI = argparse.ArgumentParser()
CLI.add_argument("--network_file", type=Path, required=True,
                 help="Path to JSON file with the network description "
                      "(similar to files exported by NEST Desktop)")
CLI.add_argument("--output_dir_path", type=Path, required=True,
                 help="Path to folder where the files with simulated data is "
                      "written")
CLI.add_argument("--simulation_time", type=float, default=None,
                 help="Time to simulate (ms)")


# List of recorders, whose data must be saved to ASCII files
RECORDERS = ("spike_recorder", "multimeter", "voltmeter")

SUPPORTED_NEST_VERSION = "3.10"

def _camel_to_snake(name):
    # Utility function to convert some parameter names that NEST Desktop
    # defines using the lower CamelCase convention and which do not agree
    # with the NEST kernel.
    # This function inserts underscores before capital letters and convert
    # the string to lowercase.
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _parse_nest_network_file(network_file):
    # Reads a network specification in JSON as produced by the NEST Desktop
    # GUI and prepares a dictionary to be used by the component function
    network_dict = dict()

    # Load JSON
    network_file = network_file.expanduser().absolute()
    with open(network_file) as f:
        network_json = json.load(f)

    # Save NEST Desktop version for validation
    network_dict['nest_desktop_version'] = network_json['version']

    # Parse kernel definitions
    simulation = network_json['simulation']
    kernel = simulation.get("kernel")
    network_dict['kernel'] = {_camel_to_snake(param): value for
                              param, value in kernel.items()} if kernel else {}

    # Parse simulation time
    network_dict['simulation_time'] = simulation.get("time")

    # Parse node definitions
    network = network_json['network']

    nodes = network.get("nodes")
    if not nodes or not isinstance(nodes, list):
        raise ValueError("Model must have a list of nodes defined.")

    network_dict['nodes'] = list()
    for node in nodes:
        node_dict = defaultdict(dict)
        for config, value in node.items():
            if config == "view":
                # Ignoring GUI/visualization settings
                continue
            elif config == "params":
                # Node parameters are defined as a list of dictionaries. In
                # each dictionary, the `id` element is the key and the `value`
                # element is the value in the dictionary passed with the
                # `params` argument in the NEST Create function that defines
                # specific parameters for the model used in the node.
                node_dict[config] = {param['id']: param['value']
                                     for param in value}
            else:
                # Copy other settings (e.g., model name)
                node_dict[config] = value

            # Set record to ASCII option in recorder nodes
            if node_dict['model'] in RECORDERS:
                node_dict['params']['record_to'] = "ascii"

        network_dict['nodes'].append(node_dict)

    # Parse connection definitions
    connections = network.get("connections")

    network_dict['connections'] = list()
    for connection in connections:
        conn_dict = dict()
        for config, value in connection.items():
            if config in ("source", "target"):
                conn_dict[config] = value
            elif config == "rule":
                # Parse the definition of the connection rule.
                # The additional parameters are defined in the "params"
                # element of the JSON connection dictionary.
                conn_dict['conn_spec'] = {'rule': value}
                if "params" in connection:
                    # Parse parameters for the connection rule
                    for spec in connection['params']:
                        conn_dict['conn_spec'][spec['id']] = spec['value']
            elif config == "synapse":
                # Parse definitions for the synapse.

                # Parse synapse model and params, if defined
                syn_model = value.get("model")
                syn_params = value.get("params")

                if syn_model and not syn_params:
                    # Use the string with the name of the model
                    conn_dict['syn_spec'] = syn_model
                elif syn_params:
                    # Parse all the synapse parameters. If an explicit model
                    # was defined, add it to the dictionary.
                    conn_dict['syn_spec'] = {spec['id']: spec['value']
                                             for spec in syn_params}
                    if syn_model:
                        conn_dict['syn_spec']['synapse_model'] = syn_model

        network_dict['connections'].append(conn_dict)

    # Parse custom model definitions
    models = network.get("models")

    network_dict["models"] = list()
    for model in models:
        model_dict = dict()
        for config, value in model.items():
            if config in ("existing", "new"):
                model_dict[config] = value
            elif config == "params":
                # NEST Desktop 4.1+ adds a `weight_recorder` parameter to
                # every copied synapse model, set to null when the network
                # has no weight recorder. NEST rejects a null
                # `weight_recorder` in `CopyModel`, so it is dropped.
                model_dict[config] = {
                    param['id']: param['value'] for param in value
                    if not (param['id'] == "weight_recorder"
                            and param['value'] is None)
                }
        network_dict["models"].append(model_dict)

    return network_dict


def _validate_network(network_dict, simulation_time):
    # Performs checks in the network configuration dictionary parsed from the
    # JSON file

    # 1. Incompatible NEST version
    nest_version = nest.__version__
    if not nest_version.startswith(SUPPORTED_NEST_VERSION):
        raise ValueError(
            f"NEST version {nest_version} is not compatible. Use"
            f"{SUPPORTED_NEST_VERSION}."
        )

    # 2. Invalid kernel attributes
    all_attrs = nest._kernel_attr_names
    read_only_attrs = nest._readonly_kernel_attrs
    valid = set(all_attrs) - set(read_only_attrs)
    requested = set(network_dict['kernel'])
    valid_requests = valid & requested
    not_valid_requests = requested - valid_requests
    if not_valid_requests:
        raise ValueError(
              f"Invalid kernel parameters: {', '.join(not_valid_requests)}.\n"
              f"It is possible to set: {', '.join(valid)}"
        )

    # 3. Invalid nodes in connection specifications
    node_ids = set(range(len(network_dict['nodes'])))
    conn_ids = set(conn['source'] for conn in network_dict['connections'])
    conn_ids |= set(conn['target'] for conn in network_dict['connections'])
    valid_nodes = conn_ids & node_ids
    not_valid_nodes = conn_ids - valid_nodes
    if not_valid_nodes:
        raise ValueError(
            "Connection refers to inexistent nodes: "
            f"{', '.join(map(str, not_valid_nodes))}"
        )

    # 4. No simulation time
    # If simulation time is not defined in the CLI, the time in the JSON will
    # be used. If neither are defined, then an error will be raised.
    if not simulation_time and not network_dict.get('simulation_time'):
        raise ValueError("No simulation time specified. Add to the JSON or "
                         "use '--simulation_time' in the CLI.")


def nest_simulation(network_file, output_dir_path, simulation_time):

    # Parse model definitions from the JSON file
    nest_network = _parse_nest_network_file(network_file)
    _validate_network(nest_network, simulation_time)

    # Use specified folder for file outputs
    output_dir = output_dir_path.expanduser().absolute()
    output_dir.mkdir(parents=True, exist_ok=True)
    nest_network['kernel']['data_path'] = str(output_dir)

    # Setup kernel attributes
    nest.ResetKernel()
    nest.set(**nest_network['kernel'])
    nest.set(overwrite_files=True)   # To avoid errors if outputs already exist

    # Create the network and simulate
    # Logic based on the template defined in
    # `src/helpers/simulation/templates/simulation-code.mustache` in the
    # NEST Desktop code repository

    # Create nodes
    nodes = []
    for node_definition in nest_network['nodes']:
        if not 'nodes' in node_definition:
            # This is not a node group.
            # Create the node with `nest.Create`.
            kwargs = {}
            if "size" in node_definition:
                kwargs['n'] = node_definition['size']
            if "params" in node_definition:
                kwargs['params'] = node_definition['params']
            node = nest.Create(node_definition["model"], **kwargs)
        else:
            # This is a node group.
            # Create the group by concatenation.
            group = node_definition['nodes']
            node = reduce(lambda n1, n2: n1 + n2,
                          [nodes[idx] for idx in group])

        nodes.append(node)

    # Create custom models (defined by copying)
    for model_definition in nest_network['models']:
        nest.CopyModel(**model_definition)

    # Connect the network
    for conn_definition in nest_network['connections']:
       pre = nodes[conn_definition['source']]
       post = nodes[conn_definition['target']]
       kwargs = {}
       for spec in ("syn_spec", "conn_spec"):
           if spec in conn_definition:
               kwargs[spec] = conn_definition[spec]
       nest.Connect(pre, post, **kwargs)

    # Run the simulation
    if not simulation_time:
        simulation_time = nest_network['simulation_time']
    nest.Simulate(simulation_time)


if __name__ == "__main__":
    args, unknown = CLI.parse_known_args()
    nest_simulation(**vars(args))
