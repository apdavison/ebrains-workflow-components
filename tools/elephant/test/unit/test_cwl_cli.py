"""Cross-check of the CWL of each Elephant tool against the argument parser of its CLI script (run
inside the elephant image; see docs/developers.md). A parameter that the CWL and the script define
differently would otherwise be dropped or changed on its way to the code."""

import argparse
import importlib
import inspect
import os
import subprocess
import sys
from pathlib import Path

import pytest
from ruamel.yaml import YAML

# The directory with the CWL files. CI mounts it separately from the tests.
TOOL_DIR = Path(os.environ.get("TOOL_DIR", Path(__file__).resolve().parents[2]))

# Values for the required inputs without a default
PLACEHOLDERS = {"File": "x", "string": "1", "int": "1", "float": "1.0"}

# Values for the required inputs whose type placeholder is not a valid value
INPUT_PLACEHOLDERS = {"sampling_period": "1 ms", "bin_size": "1 ms"}


class Tool:
    """The interfaces of a tool: its CWL, and the module and parser of its CLI script."""

    def __init__(self, cwl_name):
        cwl = YAML(typ="safe").load(TOOL_DIR / cwl_name)
        self.inputs = cwl["inputs"]
        self.outputs = cwl["outputs"]
        # The named types of the SchemaDefRequirement, as inputs refer to them
        schema_types = (cwl.get("requirements", {})
                        .get("SchemaDefRequirement", {}).get("types", []))
        self.types = {f"#{schema['name']}": schema for schema in schema_types}
        self.module = importlib.import_module(Path(cwl["baseCommand"]).stem)
        self.function = getattr(self.module, self.module.__name__.removesuffix("_cli"))
        self.actions = {action.option_strings[0]: action for action in self.module.CLI._actions
                        if not isinstance(action, argparse._HelpAction)}

    def default_arguments(self):
        """The arguments that a CWL runner passes if only the required inputs are given."""
        arguments = []
        for name, spec in self.inputs.items():
            prefix = spec["inputBinding"]["prefix"]
            if "default" in spec:
                value = spec["default"]
            elif is_optional(spec["type"]):
                continue
            else:
                value = INPUT_PLACEHOLDERS.get(name, placeholder(spec["type"]))
            if value is True:
                arguments.append(prefix)
            elif isinstance(value, list):
                # an array is bound as one prefix followed by its items
                arguments.extend([prefix, *map(str, value)])
            elif value is not False:
                arguments.extend([prefix, str(value)])
        return arguments


def is_optional(cwl_type):
    if isinstance(cwl_type, list):
        return "null" in cwl_type
    return isinstance(cwl_type, str) and cwl_type.endswith("?")


def placeholder(cwl_type):
    if isinstance(cwl_type, dict) and cwl_type["type"] == "enum":
        return cwl_type["symbols"][0]
    return PLACEHOLDERS[cwl_type]


@pytest.fixture(params=["butterworth_filter.cwl", "wavelet_transform.cwl",
                        "instantaneous_rate.cwl",
                        "spike_interval_statistics.cwl",
                        "zscore.cwl", "hilbert_transform.cwl",
                        "cross_correlation_function.cwl",
                        "mean_firing_rate.cwl", "time_histogram.cwl",
                        "welch_power_spectrum.cwl",
                        "multitaper_power_spectrum.cwl"])
def tool(request):
    return Tool(request.param)


def test_prefixes_match_flags(tool):
    prefixes = [spec["inputBinding"]["prefix"] for spec in tool.inputs.values()]
    assert sorted(prefixes) == sorted(tool.actions)


def test_flags_match_function_parameters(tool):
    # the script calls `function(**vars(args))`
    destinations = {action.dest for action in tool.actions.values()}
    assert destinations == set(inspect.signature(tool.function).parameters)


def test_one_owner_per_default(tool):
    problems = []
    for name, spec in tool.inputs.items():
        prefix = spec["inputBinding"]["prefix"]
        action = tool.actions.get(prefix)
        if action is None:
            problems.append(f"{name}: the script has no flag {prefix}")
        elif str(spec["type"]).rstrip("?") == "boolean":
            if not isinstance(action, argparse._StoreTrueAction) or action.default is not False:
                problems.append(f"{name}: a boolean must be a `store_true` flag")
        elif is_optional(spec["type"]) and "default" not in spec:
            if action.required or action.default is not None:
                problems.append(f"{name}: optional in the CWL, so the flag must not be required and "
                                "its default must be None")
        elif not action.required:
            problems.append(f"{name}: required or with a default in the CWL, so the flag must be "
                            "required")
    assert not problems, "\n".join(problems)


def test_flags_take_a_value(tool):
    # with nargs="?", a flag without a value is None instead of an error
    assert [flag for flag, action in tool.actions.items() if action.nargs == "?"] == []


def test_default_job_parses(tool):
    args = tool.module.CLI.parse_args(tool.default_arguments())
    for spec in tool.inputs.values():
        if str(spec["type"]).rstrip("?") == "boolean":
            dest = tool.actions[spec["inputBinding"]["prefix"]].dest
            assert getattr(args, dest) is spec["default"], dest


def test_script_rejects_unknown_flags(tool):
    # runs the script, as the parsing method is only called in its entry point
    result = subprocess.run(
        [sys.executable, tool.module.__file__, *tool.default_arguments(), "--unknown_flag", "1"],
        capture_output=True, text=True)
    assert result.returncode == 2, result.stderr
    assert "unrecognized arguments: --unknown_flag 1" in result.stderr
    assert tool.module.CLI.allow_abbrev is False


def test_input_and_output_ids_are_unique(tool):
    assert not set(tool.inputs) & set(tool.outputs)


def test_enum_symbols_match_choices(tool):
    # an enum of the CWL, inline or as the items of an array, lists exactly
    # the values that the script accepts, where the script restricts them
    # with `choices`
    problems = []
    for name, spec in tool.inputs.items():
        types = (spec["type"] if isinstance(spec["type"], list)
                 else [spec["type"]])
        # the items of an array may be a named type of the CWL
        types = [tool.types.get(cwl_type["items"], cwl_type["items"])
                 if isinstance(cwl_type, dict) and cwl_type["type"] == "array"
                 else cwl_type for cwl_type in types]
        enums = [cwl_type for cwl_type in types
                 if isinstance(cwl_type, dict) and cwl_type["type"] == "enum"]
        choices = tool.actions[spec["inputBinding"]["prefix"]].choices
        if enums and choices is not None:
            if sorted(enums[0]["symbols"]) != sorted(choices):
                problems.append(f"{name}: {enums[0]['symbols']} != {choices}")
    assert not problems, "\n".join(problems)


def test_instantaneous_rate_kernels_match_elephant():
    # the script accepts every kernel of the installed Elephant, while the CWL lists them, so an
    # update of Elephant that adds, renames, or removes a kernel must be reflected in the CWL
    tool = Tool("instantaneous_rate.cwl")
    kernels = tool.inputs["kernel"]["type"]["symbols"]
    assert sorted(kernels) == sorted(["auto", *tool.module.KERNELS])


def test_instantaneous_rate_default_selection():
    # the CWL default "all" selects every spike train
    tool = Tool("instantaneous_rate.cwl")
    args = tool.module.CLI.parse_args(tool.default_arguments())
    assert args.spike_train_index == slice(None)


def test_spike_interval_statistics_measures_match_cli():
    # the measures are an array of an enum that the CWL defines in its SchemaDefRequirement
    tool = Tool("spike_interval_statistics.cwl")
    cwl = YAML(typ="safe").load(TOOL_DIR / "spike_interval_statistics.cwl")
    types = {schema["name"]: schema
             for schema in cwl["requirements"]["SchemaDefRequirement"]["types"]}
    assert tool.inputs["measures"]["type"]["items"] == "#isi_measure"
    assert types["isi_measure"]["symbols"] == tool.actions["--measures"].choices
