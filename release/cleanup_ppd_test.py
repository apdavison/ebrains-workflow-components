#!/usr/bin/env python
"""Delete the KG nodes created by a release run, using its release-record.json.

`release.py --release` writes released/releases/<tag>/release-record.json listing every node it created (each
WorkflowRecipeVersion plus its WebResource and FileRepository, and any Person/ORCID nodes newly
created for developer attribution). This script deletes exactly those, unlinking each version from
its parent recipe's has_versions first, and removing the run-created Person/ORCID nodes after the
versions that reference them. It deliberately never rediscovers nodes from has_versions — that list
also holds pre-existing, legitimate versions (mirrored from prod, recorded as last_released), so
deleting from it would destroy real records. Resolved (pre-existing) Persons are never recorded, so
they are never touched.

For versions with no record (e.g. earlier test runs), pass --version-id repeatedly; the children
(full_documentation, repository) and parent recipe are resolved from each node instead.

Dry-run by default; pass --commit to delete. Requires fairgraph.
Auth via EBRAINS_CLIENT_ID/EBRAINS_CLIENT_SECRET, else device flow.
"""

import argparse
import json
import os
from pathlib import Path


def make_client(host):
    from fairgraph import KGClient
    cid, secret = os.environ.get("EBRAINS_CLIENT_ID"), os.environ.get("EBRAINS_CLIENT_SECRET")
    if cid and secret:
        return KGClient(host=host, client_id=cid, client_secret=secret)
    return KGClient(host=host)


def uuid_of(x):
    """UUID (last path segment) from an @id string or a KG object/proxy."""
    if x is None:
        return None
    s = getattr(x, "id", None) or x
    return str(s).rsplit("/", 1)[-1]


def build_plan(entries, client):
    """Resolve each entry into (recipe_id, version_id, [child_ids]); skip versions already gone."""
    from fairgraph.openminds.computation import WorkflowRecipeVersion
    plan = []
    for e in entries:
        vid = e["version_id"]
        version = WorkflowRecipeVersion.from_id(vid, client, release_status="any")
        if version is None:
            print(f"  not found: {uuid_of(vid)} (already deleted?)")
            continue
        child_ids = [c for c in (e.get("web_resource_id"), e.get("file_repository_id")) if c]
        if not child_ids:  # recordless: resolve children from the node's own links
            for attr in ("full_documentation", "repository"):
                obj = getattr(version, attr, None)
                if obj is not None and getattr(obj, "id", None):
                    child_ids.append(obj.id)
        recipe_id = e.get("recipe_id")
        if not recipe_id:
            rel = getattr(version, "is_version_of", None)
            try:
                recipe = rel.resolve(client, release_status="any") if rel else None
            except Exception:
                recipe = None
            recipe_id = getattr(recipe, "id", None)
        plan.append((recipe_id, vid, child_ids))
    return plan


def unlink_from_recipe(client, recipe_id, version_id):
    """Remove version_id from the recipe's has_versions and re-save (drops the dangling ref)."""
    from fairgraph.openminds.computation import WorkflowRecipe
    recipe = WorkflowRecipe.from_id(recipe_id, client, release_status="any")
    if recipe is None:
        return False
    existing = recipe.has_versions or []
    if not isinstance(existing, (list, tuple)):
        existing = [existing]
    kept = [v for v in existing if uuid_of(v) != uuid_of(version_id)]
    if len(kept) == len(existing):
        return False
    recipe.has_versions = kept or None
    recipe.save(client, recursive=False)
    return True


def main():
    ap = argparse.ArgumentParser(description="Delete the KG nodes created by a release run")
    ap.add_argument("--record", default=None,
                    help="release-record.json to consume (default: the one under released/releases/<tag>/, "
                         "if there is exactly one)")
    ap.add_argument("--version-id", action="append", default=[], metavar="ID",
                    help="clean these version @ids instead of a record (repeatable)")
    ap.add_argument("--host", default=None, help="KG host (default: record's host, else PPD)")
    ap.add_argument("--commit", action="store_true", help="actually delete (default: dry run)")
    args = ap.parse_args()

    host = args.host
    persons = []
    if args.version_id:
        entries = [{"version_id": v} for v in args.version_id]
    else:
        record = args.record
        if record is None:
            found = sorted(Path("released/releases").glob("*/release-record.json"))
            if len(found) != 1:
                ap.error("pass --record: expected exactly one released/releases/<tag>/release-record.json, "
                         f"found {len(found)}")
            record = found[0]
        rec = json.loads(Path(record).read_text())
        entries = rec.get("created", [])
        persons = rec.get("created_persons", [])
        host = host or rec.get("host")
    host = host or "core.kg-ppd.ebrains.eu"

    client = make_client(host)
    plan = build_plan(entries, client)
    if not plan and not persons:
        print("Nothing to delete.")
        return

    print(f"\nkg={host} — plan for {len(plan)} version(s):")
    for recipe_id, vid, child_ids in plan:
        print(f"  version {uuid_of(vid)}")
        if recipe_id:
            print(f"    unlink from recipe {uuid_of(recipe_id)}")
        for cid in child_ids:
            print(f"    delete child   {uuid_of(cid)}")
    if persons:
        print(f"  run-created persons ({len(persons)}), deleted after the versions above:")
        for p in persons:
            print(f"    delete Person  {uuid_of(p.get('person_id'))}"
                  + (f" + ORCID {uuid_of(p['orcid_id'])}" if p.get("orcid_id") else ""))

    if not args.commit:
        print("\nDry run — pass --commit to delete.")
        return

    print()
    deleted = 0
    for recipe_id, vid, child_ids in plan:
        if recipe_id and unlink_from_recipe(client, recipe_id, vid):
            print(f"  unlinked {uuid_of(vid)} from recipe {uuid_of(recipe_id)}")
        for cid in child_ids:
            client.delete_instance(uuid_of(cid))
            print(f"  deleted child   {uuid_of(cid)}")
        client.delete_instance(uuid_of(vid))
        print(f"  deleted version {uuid_of(vid)}")
        deleted += 1
    # Persons last: the versions above referenced them via `developers`. Delete the Person then its
    # ORCID (idempotent — a missing node just 404s, like the shared FileRepository).
    for p in persons:
        if p.get("person_id"):
            client.delete_instance(uuid_of(p["person_id"]))
            print(f"  deleted Person  {uuid_of(p['person_id'])}")
        if p.get("orcid_id"):
            client.delete_instance(uuid_of(p["orcid_id"]))
            print(f"  deleted ORCID   {uuid_of(p['orcid_id'])}")
    print(f"\nDeleted {deleted} version(s) and their children"
          + (f", plus {len(persons)} run-created person(s)." if persons else "."))


if __name__ == "__main__":
    main()
