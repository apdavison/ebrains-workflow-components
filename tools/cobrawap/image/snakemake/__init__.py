"""
Replacement for the Snakemake package.

The Cobrawap block scripts and utilities import Snakemake only for its logger.
This package provides that logger, such that the block scripts can run without
installing Snakemake.
"""
