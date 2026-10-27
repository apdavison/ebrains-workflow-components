"""Unit tests for extract_ephys_features_cli.py (run inside the bluepyefe image; see docs/developers.md)."""

import json
from pathlib import Path

import extract_ephys_features_cli as cli

# The sample recordings used by the workflow test, in the parent test/ directory
TEST_DIR = Path(__file__).resolve().parent.parent
FEATURES = ["Spikecount", "mean_frequency", "ISI_CV", "AP1_amp", "AP_width"]


def test_parse_features_splits_on_commas():
    assert cli.parse_features("Spikecount,AP1_amp") == ["Spikecount", "AP1_amp"]
    assert cli.parse_features("Spikecount") == ["Spikecount"]


def test_extract_features_writes_requested_features(tmp_path):
    output_file = tmp_path / "features.json"
    cli.extract_features(
        input_file_current=str(TEST_DIR / "B95_Ch0_IDRest_107.ibw"),
        input_file_voltage=str(TEST_DIR / "B95_Ch3_IDRest_107.ibw"),
        output_file=output_file,
        features=FEATURES,
        current_unit="pA",
        voltage_unit="mV",
        time_unit="s",
        time_step=0.00025,
        ljp=14.0,
        protocol_name="IDRest",
    )
    efeatures = json.loads(output_file.read_text())
    assert set(FEATURES) <= set(efeatures)
    # the sample recording contains action potentials
    assert efeatures["Spikecount"] > 0
