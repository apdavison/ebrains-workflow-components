"""Checks of the CWL files of the kg tool against the command-line interface of the program that
they run (run inside the kg image; see docs/developers.md and testing/cwl_cli.py)."""

from pathlib import Path
import sys

try:
    import cwl_cli
except ImportError:   # in a checkout, without CI's mount of the repository's testing/ directory
    sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent / "testing"))
    import cwl_cli


class TestCWLFiles(cwl_cli.CWLChecks):
    tool_dir = cwl_cli.tool_dir(__file__)
    cwl_files = ["download_KG_datafile.cwl"]
    # The token is passed in a file (--token-file, in `arguments`), and the output globs rely on
    # the default download directory and ID file.
    unexposed = {"download_KG_datafile.cwl": ["--token", "--download-dir", "--id-file"]}
