"""Checks of the CWL files of the bluepyefe tool against the command-line interface of the program
that they run (run inside the bluepyefe image; see docs/developers.md and testing/cwl_cli.py)."""

from pathlib import Path
import sys

try:
    import cwl_cli
except ImportError:   # in a checkout, without CI's mount of the repository's testing/ directory
    sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent / "testing"))
    import cwl_cli


class TestCWLFiles(cwl_cli.CWLChecks):
    tool_dir = cwl_cli.tool_dir(__file__)
    cwl_files = ["extract_ephys_features.cwl"]
