#!/usr/bin/env python
"""
This script downloads the data for a dataset identified by an EBRAINS KnowledgeGraph UUID
to a local directory.

By running this script, you agree to accept the EBRAINS terms of use.

Author: Andrew Davison, CNRS
Year: 2023
"""

import os
import json
from pathlib import Path
import zipfile
import requests
import click

from fairgraph import KGClient
from fairgraph.openminds.core import DatasetVersion


@click.command()
@click.argument("uuid")
@click.argument("file_path")
@click.option("--token", default=None, help="An EBRAINS OIDC Bearer token")
@click.option(
    "-d",
    "--download-dir",
    default="downloads",
    help="The directory into which data will be downloaded.",
)
@click.option(
    "--id-file",
    default="datafile_id.txt",
    help="File to write the downloaded file's ID in the KG to.",
)
def main(uuid, file_path, token, download_dir, id_file):
    client = KGClient(token=token, host="core.kg.ebrains.eu")
    dataset_version = DatasetVersion.from_id(uuid, client, scope="any", follow_links={"repository": {"files": {}}})
    for file_ in dataset_version.repository.files:
        if file_path in str(file_.iri):
            file_.download(Path(download_dir) / Path(file_path), client, accept_terms_of_use=True)
            # the file's KG ID, so that the workflow's provenance record can reference the
            # registered file directly
            Path(id_file).write_text(str(file_.uuid) + "\n")
            break


if __name__ == "__main__":
    main()
