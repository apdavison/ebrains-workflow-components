#!/usr/bin/env python
"""
This script downloads the data for a dataset identified by an EBRAINS KnowledgeGraph UUID
to a local directory.

By running this script, you agree to accept the EBRAINS terms of use.

Author: Andrew Davison, CNRS
Year: 2023
"""

import functools
import socket
from pathlib import Path
from urllib.error import URLError

import click
import requests

from fairgraph import KGClient
from fairgraph.errors import AuthenticationError
from fairgraph.openminds.core import DatasetVersion

KG_HOST = "core.kg.ebrains.eu"
# (connect, read) timeouts in seconds; fairgraph and kg-core set none, so an unreachable KG would
# otherwise hang for ever
TIMEOUT = (20, 300)


def set_default_timeouts(timeout=TIMEOUT):
    """Give every `requests.request` call without a timeout (kg-core's) this one, and every socket
    (fairgraph's urlretrieve, for the file itself) the read timeout."""
    if getattr(requests.request, "_ewl_default_timeout", False):
        return
    original = requests.request

    @functools.wraps(original)
    def request(*args, **kwargs):
        kwargs.setdefault("timeout", timeout)
        return original(*args, **kwargs)

    request._ewl_default_timeout = True
    requests.request = request
    socket.setdefaulttimeout(timeout[1])


def read_token(token, token_file):
    if token_file:
        return Path(token_file).read_text().strip()
    return token


def download(uuid, file_path, token, download_dir, id_file, host=KG_HOST):
    client = KGClient(token=token, host=host)
    click.echo(f"Looking up dataset version {uuid} in the Knowledge Graph at {host}")
    dataset_version = DatasetVersion.from_id(uuid, client, scope="any", follow_links={"repository": {"files": {}}})
    for file_ in dataset_version.repository.files:
        if file_path in str(file_.iri):
            local_path = Path(download_dir) / Path(file_path)
            click.echo(f"Downloading {file_.iri}")
            file_.download(local_path, client, accept_terms_of_use=True)
            click.echo(f"Downloaded {local_path} ({local_path.stat().st_size} bytes)")
            # the file's KG ID, so that the workflow's provenance record can reference the
            # registered file directly
            Path(id_file).write_text(str(file_.uuid) + "\n")
            return local_path
    raise click.ClickException(f"Dataset version {uuid} has no file whose path contains '{file_path}'")


@click.command()
@click.argument("uuid")
@click.argument("file_path")
@click.option("--token", envvar="EBRAINS_TOKEN", default=None,
              help="An EBRAINS OIDC Bearer token (or set EBRAINS_TOKEN)")
@click.option("--token-file", default=None, type=click.Path(exists=True, dir_okay=False),
              help="A file containing the token; used instead of --token, so that the token isn't "
                   "on the command line")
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
def main(uuid, file_path, token, token_file, download_dir, id_file):
    set_default_timeouts()
    try:
        download(uuid, file_path, read_token(token, token_file), download_dir, id_file)
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout, URLError,
            socket.timeout) as err:
        raise click.ClickException(
            f"Can't reach the EBRAINS Knowledge Graph at {KG_HOST} (or the file's storage): {err}")
    except AuthenticationError:
        raise click.ClickException(
            f"The EBRAINS Knowledge Graph at {KG_HOST} refused the token: it is invalid or has "
            "expired; get a fresh one.")


if __name__ == "__main__":
    main()
