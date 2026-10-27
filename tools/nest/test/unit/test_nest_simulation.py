"""Unit tests for nest_simulation_cli.py (run inside the nest image; see docs/developers.md).

A minimal example to build on: tests use only the Python standard library, pytest's fixtures (here
`tmp_path`) and the modules installed in the image."""

import json

import nest_simulation_cli as cli


def test_parse_network_file_minimal(tmp_path):
    network = {
        "version": "4.1",
        "simulation": {"time": 100.0, "kernel": {"resolution": 0.1}},
        "network": {
            "nodes": [
                {"model": "poisson_generator", "params": [{"id": "rate", "value": 8000.0}]},
                {"model": "iaf_psc_alpha", "size": 10},
                {"model": "spike_recorder"},
            ],
            "connections": [{"source": 0, "target": 1}, {"source": 1, "target": 2}],
            "models": [],
        },
    }
    network_file = tmp_path / "network.json"
    network_file.write_text(json.dumps(network))

    parsed = cli._parse_nest_network_file(network_file)

    assert parsed["simulation_time"] == 100.0
    assert parsed["kernel"] == {"resolution": 0.1}
    assert parsed["nodes"][0]["params"] == {"rate": 8000.0}
    assert parsed["nodes"][1]["size"] == 10
    # recorders always write to files, so the CWL tool can collect them
    assert parsed["nodes"][2]["params"] == {"record_to": "ascii"}
    assert parsed["connections"] == [{"source": 0, "target": 1}, {"source": 1, "target": 2}]
