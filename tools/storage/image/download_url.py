#!/usr/bin/env python3
"""Download a file from a URL, so that a workflow works on (and its provenance records) a local copy."""

import argparse
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

CHUNK_SIZE = 1024 * 1024


def file_name_from_url(url):
    """The last segment of the URL's path, decoded (e.g. "a%20b.swc" -> "a b.swc")."""
    name = unquote(Path(urlparse(url).path).name)
    if not name:
        raise ValueError(f"Can't take a file name from {url}: please give one")
    return name


def download_url(url, file_name=None, timeout=60):
    """Download `url` to `file_name` (by default, the last segment of the URL's path) in the current
    directory, and return the local path."""
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError(f"Only http and https URLs can be downloaded, not {url}")
    path = Path(file_name or file_name_from_url(url))
    if path.name != str(path):
        raise ValueError(f"The file name must not contain a directory: {path}")
    with requests.get(url, stream=True, timeout=timeout) as response:
        response.raise_for_status()
        with open(path, "wb") as fp:
            for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                fp.write(chunk)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="URL of the file to download (http or https)")
    parser.add_argument("--file-name", default=None,
                        help="name of the downloaded file (default: the last segment of the URL's path)")
    args = parser.parse_args(argv)
    path = download_url(args.url, args.file_name)
    print(f"Downloaded {args.url} to {path} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
