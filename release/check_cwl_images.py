#!/usr/bin/env python
"""Check that every tool CWL references its image as exactly `<image>:latest`.

The release rewrites `<image>:latest` to the pinned digest, so a committed CWL that points at another
image or tag would be released unpinned. While developing it's fine to point a CWL at another tag
(e.g. a personal `:dev-<name>` tag), but it must be back to `:latest` before the change is merged.
CI runs this in every merge-request and main pipeline (job `check_cwl_images`):

    python release/check_cwl_images.py

A CWL listed in components.yaml must reference its manifest image. A CWL not listed there yet (a new
tool under development) must at least reference an image in the registry, as `:latest`.
"""

import sys

import yaml

from release import DOCKER_PULL, MANIFEST, ROOT, check_cwl_image_ref


def main():
    manifest = yaml.safe_load(MANIFEST.read_text())
    images = {c["cwl"]: c["image"] for c in manifest["components"].values() if c.get("image")}
    registry = manifest["defaults"]["registry"]
    problems = []
    for path in sorted(ROOT.glob("tools/*/*.cwl")):
        cwl = path.relative_to(ROOT).as_posix()
        if cwl in images:
            problem = check_cwl_image_ref(cwl, images[cwl])
        else:
            found = [r[1] for r in DOCKER_PULL.findall(path.read_text())]
            ok = len(found) == 1 and found[0].startswith(registry + "/") and found[0].endswith(":latest")
            problem = None if ok else f"{cwl}: dockerPull is {found or 'missing'}, expected {registry}/<tool>:latest"
        if problem:
            problems.append(problem)
    if problems:
        print("Tool CWLs must reference their image as :latest before merging (the release pins that "
              "string to a digest):")
        print("\n".join(f"  {p}" for p in problems))
        return 1
    print(f"All {len(list(ROOT.glob('tools/*/*.cwl')))} tool CWLs reference their image as :latest.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
