"""Tests for convert_cwlprov_to_ebrains.py.

The end-to-end tests convert a CWLProv research object recorded from fixtures/workflow (see
fixtures/make_fixture.sh), with the container engine replaced by fakes, so they need neither a
container engine nor network access. Run from the repository root with

    pytest examples/scripts/tests
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import convert_cwlprov_to_ebrains as conv  # noqa: E402

FIXTURE_RO = Path(__file__).parent / "fixtures" / "provenance"
URL = "https://raw.githubusercontent.com/apdavison/ebrains-workflow-components/e61efd5900ef6d0d9f99219247cd277ac9ba8649/tools/morph-tool/test/README.md"
FAKE_TOKEN = "not-a-real-token"


# --- functions -------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, binding, expected", [
    ("a.txt", {}, ["a.txt"]),
    (4, {"prefix": "--order"}, ["--order", "4"]),
    (4, {"prefix": "--order=", "separate": False}, ["--order=4"]),
    (True, {"prefix": "--quiet"}, ["--quiet"]),
    (False, {"prefix": "--quiet"}, []),
    (True, {}, []),
    ([], {"prefix": "--files"}, []),
    (["a", "b"], {}, ["a", "b"]),
    (["a", "b"], {"prefix": "-f"}, ["-f", "a", "b"]),
    ([1, 2, 3], {"prefix": "--sizes", "itemSeparator": ","}, ["--sizes", "1,2,3"]),
])
def test_command_line_arguments(value, binding, expected):
    assert conv.command_line_arguments(value, binding) == expected


@pytest.mark.parametrize("base_command, expected", [
    ("python", []),
    (["python", "-m", "package.module"], ["-m", "package.module"]),
    (["morph-tool", "convert", "file"], ["morph-tool", "convert", "file"]),
    ("count_lines.py", ["count_lines.py"]),
])
def test_base_command_arguments(base_command, expected):
    assert conv.base_command_arguments(base_command) == expected


KEYWORDS = "https://schema.org/keywords"


@pytest.mark.parametrize("label, plan, expected", [
    ("anything", {KEYWORDS: ["data transfer"]}, "data transfer"),
    ("anything", {KEYWORDS: ["neuron morphology"]}, "data analysis"),
    ("anything", {KEYWORDS: ["neuron morphology", "visualization"]}, "visualization"),
    ("Spectral analysis", {}, "data analysis"),
    ("Data visualisation", {KEYWORDS: ["unknown"]}, "visualization"),
    ("Something else", {}, None),
])
def test_guess_computation_type(label, plan, expected):
    assert conv.guess_computation_type(label, plan) == expected


def test_uuid_from_uri():
    assert conv.uuid_from_uri("https://kg.ebrains.eu/api/instances/abc-123") == "abc-123"
    assert conv.uuid_from_uri("abc-123") == "abc-123"
    assert conv.uuid_from_uri(None) is None


def test_uuid_from_urn():
    assert conv.uuid_from_urn("urn:uuid:abc-123") == "abc-123"
    assert conv.uuid_from_urn("arcp://uuid,abc/workflow") is None


def test_job_value_as_input_file_by_url():
    value = {"class": "File", "location": "https://example.org/data/a%20b.swc"}
    assert conv.job_value_as_input(value, "#main/step/x") == {
        "role": "#main/step/x",
        "file_name": "a b.swc",
        "location": "https://example.org/data/a%20b.swc",
    }


def test_job_value_as_input_file_with_checksum():
    value = {"class": "File", "location": "https://example.org/a.txt", "basename": "a.txt",
             "checksum": "sha1$0123abcd", "size": 42}
    item = conv.job_value_as_input(value, "#r")
    assert item["hash"] == {"algorithm": "SHA-1", "value": "0123abcd"}
    assert item["size"] == 42


def test_job_value_as_input_local_file_has_no_location():
    item = conv.job_value_as_input({"class": "File", "path": "/data/a.txt"}, "#r")
    assert item == {"role": "#r", "file_name": "a.txt"}


def test_job_value_as_input_values():
    assert conv.job_value_as_input(0.5, "#r") == {"role": "#r", "value": 0.5}
    assert conv.job_value_as_input([1, 2], "#r") == {
        "role": "#r", "value": [{"role": "#r", "value": 1}, {"role": "#r", "value": 2}]}


# --- converting a recorded run ---------------------------------------------------------------------

def fake_container_engine(patch):
    """Replace the converter's calls to the container engine (podman or docker) with fakes."""
    patch.setattr(conv, "get_container_system_info", lambda engine: {
        "KernelVersion": "6.0", "OperatingSystem": "Fake OS", "OSType": "linux",
        "Architecture": "x86_64", "NCPU": 2, "MemTotal": 1024})
    patch.setattr(conv, "get_software_version_from_container", lambda image, command, engine: "3.11.0")
    patch.setattr(conv, "get_python_dependencies", lambda image, engine: {"numpy": "2.0.0"})
    patch.setattr(conv, "get_image_architecture", lambda image, engine: "amd64")


@pytest.fixture(scope="module")
def record(tmp_path_factory):
    """The fixture research object, converted with a fake container engine."""
    patch = pytest.MonkeyPatch()
    fake_container_engine(patch)
    try:
        output = tmp_path_factory.mktemp("converted") / "record.json"
        conv.main(str(FIXTURE_RO), "podman", None, output_file=str(output))
        yield json.loads(output.read_text())
    finally:
        patch.undo()


def stage(record, description_part, input_name=None):
    """The stage with this (part of a) description, and if given, an input with this file name."""
    found = [s for s in record["stages"]
             if description_part in s["description"]
             and (input_name is None or any(i.get("file_name") == input_name for i in s["input"]))]
    assert len(found) == 1, [s["description"] for s in found]
    return found[0]


def test_command_line_tool_stages_are_recorded(record):
    # the inline ExpressionTool step (describe) is not a stage
    assert sorted(s["description"] for s in record["stages"]) == [
        "Concatenate files (fixture)", "Count lines (fixture)", "Count lines (fixture)",
        "Download a file (fixture)", "Gather files (fixture)", "List a folder (fixture)"]
    assert [s["start_time"] for s in record["stages"]] == sorted(s["start_time"] for s in record["stages"])


def test_ids_are_those_of_the_runs(record):
    run_ids = [s["id"] for s in record["stages"]] + [record["id"]]
    assert all(run_ids) and len(set(run_ids)) == len(run_ids)


def test_download_records_the_remote_file_with_the_copy_checksum(record):
    download = stage(record, "Download")
    [remote] = download["input"]
    [copy] = download["output"]
    assert remote["location"] == URL
    assert remote["file_name"] == "README.md"
    assert remote["hash"] == copy["hash"] and remote["hash"]["algorithm"] == "SHA-1"
    assert remote["size"] == copy["size"] > 0
    assert copy["location"] is None
    assert download["type"] == "data transfer"
    assert download["launch_config"]["arguments"] == [
        "curl", "--silent", "--show-error", "--fail", "--location", "--remote-name", URL]


def test_unrecorded_file_given_by_url_is_filled_in(record):
    # cwltool records no input for this step: its File is given by its URL
    count_remote = [s for s in record["stages"] if s["description"] == "Count lines (fixture)"
                    and any(i.get("location") == URL for i in s["input"])]
    assert len(count_remote) == 1
    [remote] = count_remote[0]["input"]
    assert remote == {"file_name": "README.md", "format": "text/markdown", "hash": None,
                      "location": URL, "size": None}
    assert count_remote[0]["launch_config"]["arguments"] == ["wc", "-l", "README.md"]
    assert count_remote[0]["type"] == "data analysis"


def test_recorded_input_from_a_step_keeps_its_checksum(record):
    download = stage(record, "Download")
    count_download = [s for s in record["stages"] if s["description"] == "Count lines (fixture)"
                      and any(i.get("hash") for i in s["input"])]
    assert len(count_download) == 1
    [copy] = count_download[0]["input"]
    assert copy["hash"] == download["output"][0]["hash"]
    assert copy["location"] is None


def test_unrecorded_merged_list_is_filled_in(record):
    # cwltool records only the token for this step, not the list merged from three sources
    concat = stage(record, "Concatenate")
    names = [i["file_name"] for i in concat["input"]]
    assert names == ["README-count.txt", "README-count.txt", "note.txt"]
    counts = [s for s in record["stages"] if s["description"] == "Count lines (fixture)"]
    count_hashes = sorted(o["hash"]["value"] for s in counts for o in s["output"])
    assert sorted(i["hash"]["value"] for i in concat["input"][:2]) == count_hashes
    # the ExpressionTool's output is recorded only as a workflow output, and found there
    assert concat["input"][2]["hash"] is not None
    assert concat["type"] == "data analysis"  # from the keyword "neuron morphology"


def test_merged_list_is_on_the_command_line_and_the_token_is_masked(record):
    args = stage(record, "Concatenate")["launch_config"]["arguments"]
    assert args == ["sh", "-c", 'shift; cat "$@"', "concat", "<MASKED SECRET>",
                    "README-count.txt", "README-count.txt", "note.txt"]


def test_token_appears_nowhere(record):
    assert FAKE_TOKEN not in json.dumps(record)
    assert record["configuration"]["token"] == "<MASKED SECRET>"


def test_record_output_with_a_null_field(record):
    # count.cwl's summary output is a record, not a file, whose field note is null: it doesn't stop
    # the conversion, and the stage's only output file is its stdout
    for count in [s for s in record["stages"] if s["description"] == "Count lines (fixture)"]:
        assert [o["file_name"] for o in count["output"]] == ["README-count.txt"]


def test_environment_uses_the_image_architecture(record):
    env = stage(record, "Download")["environment"]
    assert env["name"] == "example.org/fixtures/curl:1.0"
    assert env["configuration"]["Architecture"] == "amd64"
    assert {"software_name": "numpy", "software_version": "2.0.0"} in env["software"]


def test_default_output_file_is_next_to_the_research_object(tmp_path, monkeypatch):
    fake_container_engine(monkeypatch)
    ro = tmp_path / "provenance"
    shutil.copytree(FIXTURE_RO, ro)
    conv.main(str(ro), "podman", None)
    assert (tmp_path / "provenance_ebrains_prov.json").exists()


def test_array_item_binding():
    binding = {"prefix": "--file"}
    assert conv.command_line_arguments(["a", "b"], {"position": 2}, binding) == ["--file", "a", "--file", "b"]
    assert conv.command_line_arguments(["a"], {"prefix": "--files"}, binding) == ["--files", "--file", "a"]
    assert conv.command_line_arguments([], {}, binding) == []


def test_array_item_binding_from_type():
    item_type = {"type": "array", "items": "string", "inputBinding": {"prefix": "--include"}}
    assert conv.array_item_binding(["null", item_type]) == {"prefix": "--include"}
    assert conv.array_item_binding(item_type) == {"prefix": "--include"}
    assert conv.array_item_binding({"type": "array", "items": "string"}) is None
    assert conv.array_item_binding("string") is None


def test_file_ids_become_input_references(record):
    # gather's Directory output holds copies of registered files, whose KG IDs it outputs as
    # gathered_file_ids: they are the stage's inputs, and not an output
    gather = stage(record, "Gather")
    references = [i for i in gather["input"] if "file_id" in i]
    assert [r["file_id"] for r in references] == [
        "00000000-0000-0000-0000-000000000001", "00000000-0000-0000-0000-000000000002"]
    assert all(o["description"] == "gathered" for o in gather["output"])
    assert len(gather["output"]) == 2


def test_prefix_before_each_item_and_list_of_values(record):
    args = stage(record, "Gather")["launch_config"]["arguments"]
    assert args[4:] == ["--labels", "first", "second",
                        "--file", "README-count.txt", "--file", "README-count.txt"]


def test_directory_input_on_the_command_line(record):
    listing = stage(record, "List a folder")
    assert listing["launch_config"]["arguments"] == ["ls", "-1", "gathered"]
    assert sorted(i["file_name"] for i in listing["input"]) == ["1-README-count.txt", "2-README-count.txt"]


def test_remote_file_output_takes_an_openminds_content_type():
    # the storage components' format comes from Python's mimetypes, which can give types that
    # aren't openMINDS content types (e.g. application/x-hdf5 for .h5), which the Prov API rejects
    item = {"role": "#main/push/remote_files", "location": "https://data-proxy.example/b/x.h5",
            "basename": "x.h5", "checksum": "sha1$0123abcd", "size": 10, "format": "application/x-hdf5"}
    output = conv.remote_file_output(item, "remote_files")
    assert output == {"description": "remote_files", "file_name": "x.h5", "format": None,
                      "hash": {"algorithm": "SHA-1", "value": "0123abcd"},
                      "location": "https://data-proxy.example/b/x.h5", "size": 10}
    item = {**item, "basename": "summary.json", "format": "application/json"}
    assert conv.remote_file_output(item, "remote_files")["format"] == "application/json"
