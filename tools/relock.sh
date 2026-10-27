#!/bin/sh
# Regenerate a tool image's lock file from its top-level dependencies.
#
#   tools/relock.sh <tool>          e.g. tools/relock.sh kg
#
# pip tools:  resolves tools/<tool>/image/requirements.txt  -> requirements.txt.lock
# conda tools: resolves tools/<tool>/image/environment.yml   -> conda-linux-64.lock
#
# Resolution runs inside the tool's own base image (the FROM line of the Dockerfile that installs the
# lock), for linux/amd64 (the platform CI builds for), so the lock matches what the image build sees.
# Uses docker by default; set CONTAINER_ENGINE=podman to use Podman.
#
# pip locks include setuptools/wheel when present (newer python images don't provide them, so
# they can be real dependencies); only pip itself is left out.
#
# Review the diff of the lock file before committing: regenerating picks up the newest versions
# allowed by the top-level file, and changing the lock changes the image's source tree, so the
# tool gets a new version at the next release.
set -eu

if [ $# -ne 1 ]; then
  echo "usage: $0 <tool>   (a directory under tools/, e.g. kg)" >&2
  exit 2
fi
ENGINE=${CONTAINER_ENGINE:-docker}
DIR="$(cd "$(dirname "$0")" && pwd)/$1/image"
[ -d "$DIR" ] || { echo "no such directory: $DIR" >&2; exit 1; }

if [ -f "$DIR/requirements.txt" ]; then
  LOCK=requirements.txt.lock
elif [ -f "$DIR/environment.yml" ]; then
  LOCK=conda-linux-64.lock
else
  echo "$DIR has neither requirements.txt nor environment.yml" >&2
  exit 1
fi

DOCKERFILE=$(grep -l "$LOCK" "$DIR"/Dockerfile* | head -1)
[ -n "$DOCKERFILE" ] || { echo "no Dockerfile in $DIR installs $LOCK" >&2; exit 1; }
BASE=$(grep -E '^FROM ' "$DOCKERFILE" | tail -1 | awk '{print $2}')
echo "resolving $DIR for $BASE (from $(basename "$DOCKERFILE")) with $ENGINE ..." >&2

TMP=$(mktemp)
trap 'rm -f "$TMP"' EXIT
if [ "$LOCK" = requirements.txt.lock ]; then
  "$ENGINE" run --rm --platform linux/amd64 -e PIP_DISABLE_PIP_VERSION_CHECK=1 -v "$DIR:/src:ro" "$BASE" sh -c \
    'pip install --no-cache-dir --quiet --root-user-action=ignore -r /src/requirements.txt >&2 && pip freeze --all | grep -v "^pip=="' \
    > "$TMP"
  HEADER="# Lock file: every Python package installed in this image, pinned. The Dockerfile installs from
# this file; requirements.txt lists the top-level dependencies it was resolved from.
# Regenerated with tools/relock.sh from requirements.txt on $BASE (linux/amd64)."
else
  "$ENGINE" run --rm --platform linux/amd64 -v "$DIR:/src:ro" "$BASE" sh -c \
    'mamba env create --quiet --name lock --file /src/environment.yml >&2 && conda list --name lock --explicit --md5' \
    > "$TMP"
  HEADER="# Lock file: every conda package in this image's environment, fixed by URL. The Dockerfile installs
# from this file; environment.yml lists the top-level dependencies it was resolved from.
# Regenerated with tools/relock.sh from environment.yml on $BASE (linux/amd64)."
fi

{ echo "$HEADER"; cat "$TMP"; } > "$DIR/$LOCK"
echo "wrote $DIR/$LOCK ($(grep -cv '^#' "$DIR/$LOCK") entries)" >&2
