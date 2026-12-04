#!/usr/bin/env python3

import argparse
import hashlib
import json
import mimetypes
import os
import sys
from pathlib import Path
import requests

DATA_PROXY_ENDPOINT = 'https://data-proxy.ebrains.eu/api/v1/buckets'
TIMEOUT = (20, 300)   # (connect, read) seconds
ACCESS_CHECK_NAME = ".ewl-access-check"


class DataProxyError(Exception):
    """A request to the Data Proxy (or to the upload URL it gave) failed. `uploaded` holds the files
    uploaded before the failure."""

    def __init__(self, message, uploaded=()):
        super().__init__(message)
        self.uploaded = list(uploaded)


def describe_failure(status_code, content, bucket_id, target):
    """One plain sentence for a failed request on `target` in bucket `bucket_id`."""
    where = f"to '{target}' in bucket '{bucket_id}'"
    if status_code == 401:
        return (f"Upload {where} refused (HTTP 401): the token is invalid or has expired; "
                "get a fresh one.")
    if status_code == 403:
        return (f"Upload {where} refused (HTTP 403): the account behind this token does not have "
                f"write access to bucket '{bucket_id}'; it needs the editor (or administrator) role "
                "in that Collab.")
    if status_code == 404:
        return (f"Upload {where} failed (HTTP 404): there is no bucket '{bucket_id}'; the bucket "
                "ID is the last part of the Collab's URL.")
    detail = content.decode(errors="replace") if isinstance(content, bytes) else str(content)
    return f"Upload {where} failed (HTTP {status_code}): {detail.strip()}"


def get_checksum(file_path):
    with open(file_path, "rb") as fp:
        return hashlib.sha1(fp.read()).hexdigest()


def get_upload_url(bucket_id, object_name, token, uploaded=(), target=None):
    """Ask the Data Proxy for a temporary URL to upload `object_name` to; this needs write access to
    the bucket, but creates nothing until something is uploaded to the URL. Errors name `target`
    (by default, `object_name`)."""
    remote_url = f"{DATA_PROXY_ENDPOINT}/{bucket_id}/{object_name}"
    try:
        response = requests.put(remote_url, headers={'Authorization': f'Bearer {token}'},
                                timeout=TIMEOUT)
    except requests.exceptions.RequestException as err:
        raise DataProxyError(f"Can't reach the EBRAINS Data Proxy: {err}", uploaded)
    if response.status_code != 200:
        raise DataProxyError(describe_failure(response.status_code, response.content, bucket_id,
                                              target or object_name), uploaded)
    return remote_url, response.json()['url']


def check_access(bucket_id, target_folder, token):
    """Raise DataProxyError unless the token gives write access to `target_folder` in the bucket."""
    folder = target_folder.strip("/")
    get_upload_url(bucket_id, f"{folder}/{ACCESS_CHECK_NAME}" if folder else ACCESS_CHECK_NAME, token,
                   target=f"{folder}/")


# function that pushes an object to a Collab bucket
def bucket_push_file(bucket_id, target_folder, token, *files):
    target_folder = target_folder.strip("/")
    remote_files = []
    for file in files:
        basename = Path(file).name
        object_name = f"{target_folder}/{basename}" if target_folder else basename
        remote_url, upload_url = get_upload_url(bucket_id, object_name, token, remote_files)
        try:
            with open(file, 'rb') as fp:
                response = requests.put(upload_url, data=fp.read(), timeout=TIMEOUT, headers={
                    "Content-Type": mimetypes.guess_type(file, strict=False)[0] or "application/octet-stream"})
        except requests.exceptions.RequestException as err:
            raise DataProxyError(f"Upload to '{object_name}' in bucket '{bucket_id}' failed: {err}",
                                 remote_files)
        if response.status_code not in (200, 201):
            raise DataProxyError(describe_failure(response.status_code, response.content, bucket_id,
                                                  object_name), remote_files)
        remote_files.append({
            "location": remote_url,
            "basename": basename,
            "checksum": f"sha1${get_checksum(file)}",
            "size": Path(file).stat().st_size,
            "format": mimetypes.guess_type(file, strict=False)[0]
        })
    return remote_files


def read_token(token_file):
    if token_file:
        return Path(token_file).read_text().strip()
    token = os.environ.get("EBRAINS_TOKEN")
    if not token:
        sys.exit("No token: give --token-file, or set EBRAINS_TOKEN")
    return token


def write_cwl_output(remote_files):
    with open("cwl.output.json", "w") as fp:
        json.dump({"remote_files": remote_files}, fp, indent=2)
        fp.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('bucket_id', help='bucket where the file will be uploaded')
    parser.add_argument('target_folder', help='path to folder within bucket')
    parser.add_argument('files', help='files to be uploaded', nargs='+')
    parser.add_argument('--token-file',
                        help='file containing the token for access to the data-proxy '
                             '(default: the EBRAINS_TOKEN environment variable)')
    args = parser.parse_args(argv)
    token = read_token(args.token_file)

    # push files to bucket; on failure, record what was uploaded (so the CWL output stays valid
    # and the step fails on its exit status alone) and explain in one line
    try:
        remote_files = bucket_push_file(args.bucket_id, args.target_folder, token, *args.files)
    except DataProxyError as err:
        write_cwl_output(err.uploaded)
        sys.exit(str(err))
    write_cwl_output(remote_files)


if __name__ == "__main__":
    main()
