#!/usr/bin/env python
"""
Merge several single-segment Neo files into one multi-segment Neo file.

This is the gather companion to a workflow-level scatter: each scattered branch
(e.g. one TVB simulation per condition) writes a Neo file with a single Segment;
this component concatenates those Segments, in input order, into one Block so
that the downstream plotting / analysis components see one file with one Segment
per condition.

Segment names and annotations (which carry the condition, e.g. b_e) are
preserved, so panel labels and provenance travel with the data.
"""

import argparse
from pathlib import Path

import neo
from neo import NixIO


def merge_blocks(input_files, output_file):
    merged = neo.Block(name="merged")
    for path in input_files:
        with NixIO(filename=str(path), mode="ro") as io:
            blocks = io.read_all_blocks()
        for block in blocks:
            for segment in block.segments:
                segment.block = merged
                merged.segments.append(segment)

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with NixIO(filename=str(output_file), mode="ow") as io:
        io.write_block(merged)


def _build_parser():
    cli = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--input_files", type=Path, nargs="+", required=True,
                     help="Neo (NIX) files to merge, in the desired segment order")
    cli.add_argument("--output_file", type=Path, required=True,
                     help="Path to the merged output NIX file")
    return cli


if __name__ == "__main__":
    args = _build_parser().parse_args()
    merge_blocks(input_files=args.input_files, output_file=args.output_file)
