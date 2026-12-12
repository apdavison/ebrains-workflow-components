"""Checks of the CWL files of the Cobrawap blocks against the command-line interfaces of the block
scripts that they run (run inside the cobrawap image; see docs/developers.md and
testing/cwl_cli.py)."""

from pathlib import Path
import sys

try:
    import cwl_cli
except ImportError:   # in a checkout, without CI's mount of the repository's testing/ directory
    sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent / "testing"))
    import cwl_cli


class TestCWLFiles(cwl_cli.CWLChecks):
    tool_dir = cwl_cli.tool_dir(__file__)
    # one CWL file per block script
    cwl_files = sorted(path.name for path in Path(tool_dir).glob("*.cwl"))
    # The script's default fit function, Gaussian, fails in the release: DoubleGaussian is the only
    # usable one, so the CWL file sets it as the default and offers no other.
    known_problems = {"trigger_detection_calc_thresholds_fitted.cwl": [
        "fit_function: the default in the CWL file ('DoubleGaussian') differs from the program's "
        "('Gaussian')"]}
