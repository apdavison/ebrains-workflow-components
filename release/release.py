#!/usr/bin/env python
"""
Release tool for the EWL CWL component library.

Currently implements `--dry-run` only: it computes what a release would change and prints it,
making NO changes (no image tags pushed, no KG nodes created, no manifest write-back, no Release).

Change detection (agreed model): the integration pipeline builds and pushes each image's `:latest`
tag, so "has image X changed since its last release?" is decided by comparing the registry's
current `<image>:latest` digest to `last_released.image_digest` in components.yaml.

Versioning: images are the versioning unit — components sharing an image bump together. Versions
are MAJOR.MINOR. The next version is `defaults.next_version` ("auto" = minor bump) unless a recipe
carries its own `next_version` override.

Requires: pyyaml, and `crane` on PATH already authenticated to the registry (read access).
"""

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "components.yaml"


def crane_digest(image_ref):
    """Return the sha256 digest of image_ref in the registry, or None if it can't be resolved."""
    try:
        out = subprocess.run(["crane", "digest", image_ref], capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def next_release_version(current, next_version):
    """'auto' -> minor bump of MAJOR.MINOR; otherwise the explicit override."""
    if next_version and next_version != "auto":
        return next_version
    major, minor = current.split(".")
    return f"{major}.{int(minor) + 1}"


def group_by_image(components):
    """Group components by image repo. Components sharing an image are one versioning unit."""
    images = {}
    for key, c in components.items():
        repo = c["image"]
        lr = c.get("last_released") or {}
        g = images.setdefault(
            repo,
            {"repo": repo, "members": [], "current_version": c["current_version"],
             "next_version": None, "last_digest": lr.get("image_digest")},
        )
        g["members"].append(key)
        if c.get("next_version"):
            g["next_version"] = c["next_version"]
        if c["current_version"] != g["current_version"]:
            print(f"WARNING: {key} current_version {c['current_version']!r} disagrees with image "
                  f"group {repo} ({g['current_version']!r}) — sharing components must stay in lockstep",
                  file=sys.stderr)
    return images


def workflow_component_refs(cwl_path, components):
    """Set of component keys referenced by a workflow CWL's `run:` step targets."""
    doc = yaml.safe_load(cwl_path.read_text())
    steps = doc.get("steps", {})
    items = steps.values() if isinstance(steps, dict) else steps
    cwl_to_key = {c["cwl"]: k for k, c in components.items()}
    refs = set()
    for step in items:
        run = step.get("run") if isinstance(step, dict) else None
        if isinstance(run, str):
            target = (cwl_path.parent / run).resolve()
            try:
                rel = target.relative_to(ROOT).as_posix()
            except ValueError:
                continue
            if rel in cwl_to_key:
                refs.add(cwl_to_key[rel])
    return refs


def compute_plan(manifest):
    default_next = manifest.get("defaults", {}).get("next_version", "auto")
    components = manifest["components"]

    image_plan = {}
    for repo, g in group_by_image(components).items():
        latest = crane_digest(f"{repo}:latest")
        override = g["next_version"] or default_next
        if latest is None:
            status, version = "unknown", None
        elif g["last_digest"] is None:
            status, version = "new", g["current_version"]          # first release ships current
        elif latest != g["last_digest"]:
            status, version = "changed", next_release_version(g["current_version"], override)
        else:
            status, version = "unchanged", None
        image_plan[repo] = {**g, "latest_digest": latest, "status": status, "release_version": version}

    changed_components = {m for p in image_plan.values() if p["status"] in ("new", "changed")
                          for m in p["members"]}

    workflow_plan = {}
    for key, e in manifest.get("examples", {}).items():
        triggers = sorted(workflow_component_refs(ROOT / e["cwl"], components) & changed_components)
        override = e.get("next_version") or default_next
        if e.get("last_released") is None:
            status, version = "new", e["current_version"]
        elif triggers:
            status, version = "changed", next_release_version(e["current_version"], override)
        else:
            status, version = "unchanged", None
        workflow_plan[key] = {"recipe_id": e["recipe_id"], "status": status,
                              "current_version": e["current_version"], "release_version": version,
                              "triggered_by": triggers}
    return image_plan, workflow_plan, components


def short(digest):
    return (digest[:17] + "…") if digest else "—"


def print_plan(image_plan, workflow_plan, components):
    print("=== DRY RUN — planned release (no changes made) ===\n")
    print("IMAGES (versioning unit):")
    for repo, p in image_plan.items():
        name = repo.rsplit("/", 1)[-1]
        if p["status"] == "unchanged":
            print(f"  {name}: unchanged at v{p['current_version']} — no release")
        elif p["status"] == "unknown":
            print(f"  {name}: WARNING could not read {repo}:latest (not built, or no registry access)")
        else:
            verb = "first release" if p["status"] == "new" else "changed"
            print(f"  {name}: {verb} — v{p['current_version']} -> v{p['release_version']}")
            old = short(p["last_digest"]) if p["status"] == "changed" else "(none)"
            print(f"      image digest {old} -> {short(p['latest_digest'])}")
            for key in p["members"]:
                print(f"      recipe {key}: + WorkflowRecipeVersion v{p['release_version']} "
                      f"under {components[key]['recipe_id']}")

    print("\nWORKFLOWS (examples):")
    for key, p in workflow_plan.items():
        if p["status"] == "unchanged":
            print(f"  {key}: unchanged at v{p['current_version']} — no release")
        else:
            verb = "first release" if p["status"] == "new" else "changed"
            why = f" (triggered by {', '.join(p['triggered_by'])})" if p["triggered_by"] else ""
            print(f"  {key}: {verb} — v{p['current_version']} -> v{p['release_version']}{why}")
            print(f"      + WorkflowRecipeVersion v{p['release_version']} under {p['recipe_id']}")

    n_img = sum(p["status"] in ("new", "changed") for p in image_plan.values())
    n_wf = sum(p["status"] in ("new", "changed") for p in workflow_plan.values())
    print(f"\nWould release {n_img} image(s) and {n_wf} workflow(s).")
    print("Dry run: no image tags pushed, no KG nodes created, no manifest write-back, no Release.")


def main():
    ap = argparse.ArgumentParser(description="EWL release tool")
    ap.add_argument("--dry-run", action="store_true",
                    help="compute and print the release plan; make no changes")
    args = ap.parse_args()

    manifest = yaml.safe_load(MANIFEST.read_text())
    image_plan, workflow_plan, components = compute_plan(manifest)

    if args.dry_run:
        print_plan(image_plan, workflow_plan, components)
        return
    print("Real release not implemented yet — run with --dry-run.", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
