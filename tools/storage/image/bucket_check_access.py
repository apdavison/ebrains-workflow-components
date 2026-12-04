#!/usr/bin/env python3
"""Check that a token gives write access to a folder in an EBRAINS Collaboratory Bucket, without
uploading anything, so that a workflow can fail at its start rather than at its final upload."""

import argparse
import json
import sys

from bucket_push_file import DataProxyError, check_access, read_token


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bucket_id', help='bucket to check')
    parser.add_argument('target_folder', help='path to folder within bucket')
    parser.add_argument('--token-file',
                        help='file containing the token for access to the data-proxy '
                             '(default: the EBRAINS_TOKEN environment variable)')
    args = parser.parse_args(argv)
    # the output is written even when the check fails, so that the step fails on its exit status
    # alone, without cwltool also reporting a missing output
    with open("cwl.output.json", "w") as fp:
        json.dump({"checked_bucket_id": args.bucket_id}, fp)
        fp.write("\n")
    try:
        check_access(args.bucket_id, args.target_folder, read_token(args.token_file))
    except DataProxyError as err:
        sys.exit(str(err))
    print(f"The token gives write access to bucket '{args.bucket_id}'")


if __name__ == "__main__":
    main()
