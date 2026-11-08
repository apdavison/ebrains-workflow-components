#!/bin/sh
# Regenerates the CWLProv research object used by the converter tests (fixtures/provenance), by
# running the fixture workflow with cwltool, without containers. Needs cwltool, curl and network
# access; the tests themselves need neither.
set -e
cd "$(dirname "$0")"
rm -rf provenance work
mkdir work
cwltool --no-container --provenance provenance --outdir work/results \
    workflow/fixture_workflow.cwl workflow/inputs.yaml > work/output.json
rm -rf work
# the engine log holds local paths (e.g. the home directory); the converter doesn't read it
rm -rf provenance/metadata/logs
