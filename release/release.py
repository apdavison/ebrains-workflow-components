#!/usr/bin/env python
"""
Release tool for the EWL CWL component library.

`--dry-run` computes what a release would change and prints it, making NO changes; `--release`
performs it (image version tags, KG registration, pinned bundle, manifest write-back).

Images are content-addressed: CI tags each image `:src-<tree>`, where <tree> is the git tree hash
of the tool's `image/` directory, and never moves that tag. A release resolves every image from the
commit being released (HEAD) — never from `:latest` — so what it releases depends only on that
commit. "Has image X changed since its last release?" compares the tree at HEAD with
`last_released.source_tree` in components.yaml.

Versioning: images are the versioning unit — components sharing an image bump together. Versions
are MAJOR.MINOR. The next version is `defaults.next_version` ("auto" = minor bump) unless a recipe
carries its own `next_version` override.

Requires: pyyaml, and `crane` on PATH already authenticated to the registry (read access).
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "components.yaml"
DATA_PROXY = "https://data-proxy.ebrains.eu/api/v1/buckets"  # EBRAINS Data Proxy endpoint
DATA_PROXY_UI = "https://data-proxy.ebrains.eu"                # Data Proxy web page (bucket browser)


def crane_digest(image_ref):
    """Return the sha256 digest of image_ref in the registry, or None if it can't be resolved."""
    try:
        out = subprocess.run(["crane", "digest", image_ref], capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def git_tree(path):
    """Git tree hash of `path` (relative to the repo root) at HEAD, or None if it isn't tracked."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", f"HEAD:{path}"],
                             capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def has_local_changes(path):
    """True if `path` has uncommitted changes (which a release, resolving HEAD, would ignore)."""
    out = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", path],
                         capture_output=True, text=True)
    return bool(out.stdout.strip())


def image_dir(c):
    """A tool's Docker build context: the `image/` directory next to its CWL."""
    return (Path(c["cwl"]).parent / "image").as_posix()


DOCKER_PULL = re.compile(r"^([ \t]*dockerPull:[ \t]*)(\S+)[ \t]*$", re.M)


def check_cwl_image_ref(cwl_rel, image):
    """A tool CWL must reference its own image as exactly `<image>:latest`: the release rewrites that
    string to the pinned digest. Returns None if it does, else a problem message. (While developing,
    a CWL may point at another tag; it must be back to `:latest` before the change reaches main.)"""
    text = (ROOT / cwl_rel).read_text()
    expected = f"{image}:latest"
    found = [r[1] for r in DOCKER_PULL.findall(text)]
    if found == [expected]:
        return None
    if len(found) != 1:
        return f"{cwl_rel}: expected one `dockerPull: {expected}`, found {len(found)}"
    return f"{cwl_rel}: dockerPull is {found[0]}, expected {expected}"


def cwl_image_problems(components):
    """check_cwl_image_ref for every tool recipe in the manifest (all are pinned into the bundle)."""
    problems = (check_cwl_image_ref(c["cwl"], c["image"]) for c in components.values() if c.get("image"))
    return [p for p in problems if p]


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
             "next_version": None, "last_digest": lr.get("image_digest"),
             "last_tree": lr.get("source_tree"), "image_dir": image_dir(c)},
        )
        g["members"].append(key)
        if image_dir(c) != g["image_dir"]:
            sys.exit(f"ERROR: {key} builds from {image_dir(c)}, but image {repo} is built from "
                     f"{g['image_dir']} — components sharing an image must share its image/ directory")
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
        tree = git_tree(g["image_dir"])
        digest = crane_digest(f"{repo}:src-{tree}") if tree else None
        override = g["next_version"] or default_next
        if g["last_digest"] is None:
            status = "new"                                        # first release ships current
        elif g["last_tree"]:
            status = "changed" if tree != g["last_tree"] else "unchanged"
        else:  # released before source trees were recorded: fall back to the image digest
            status = "changed" if digest != g["last_digest"] else "unchanged"
        if status in ("new", "changed") and digest is None:
            status = "not built"   # no :src-<tree> image: the commit's main pipeline hasn't built it
        version = (g["current_version"] if status == "new"
                   else next_release_version(g["current_version"], override) if status == "changed"
                   else None)
        image_plan[repo] = {**g, "tree": tree, "digest": digest, "status": status,
                            "release_version": version,
                            "local_changes": has_local_changes(g["image_dir"])}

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
        workflow_plan[key] = {"recipe_id": e["recipe_id"], "status": status, "cwl": e["cwl"],
                              "current_version": e["current_version"], "release_version": version,
                              "triggered_by": triggers}
    return image_plan, workflow_plan, components


def short(digest):
    return (digest[:17] + "…") if digest else "—"


def authors_line(cwl_rel):
    """'developers (from s:author): ...' preview for the dry run, or None if the CWL has no authors."""
    authors = cwl_authors(cwl_rel)
    if not authors:
        return None
    names = ", ".join(name or ident for name, ident in authors)
    return f"      developers (from s:author): {names}"


def print_plan(image_plan, workflow_plan, components):
    print("=== DRY RUN — planned release (no changes made) ===\n")
    print("IMAGES (versioning unit):")
    for repo, p in image_plan.items():
        name = repo.rsplit("/", 1)[-1]
        if p["local_changes"]:
            print(f"  {name}: NOTE {p['image_dir']} has uncommitted changes — the plan reflects HEAD only")
        if p["status"] == "unchanged":
            print(f"  {name}: unchanged at v{p['current_version']} — no release")
        elif p["status"] == "not built":
            print(f"  {name}: ERROR no image {repo}:src-{p['tree']} — {p['image_dir']} at HEAD has not "
                  f"been built (has the main pipeline for this commit finished?)")
        else:
            verb = "first release" if p["status"] == "new" else "changed"
            print(f"  {name}: {verb} — v{p['current_version']} -> v{p['release_version']}")
            print(f"      source tree {short(p['last_tree']) if p['last_tree'] else '(none)'} -> "
                  f"{short(p['tree'])}  ({p['image_dir']})")
            old = short(p["last_digest"]) if p["status"] == "changed" else "(none)"
            print(f"      image digest {old} -> {short(p['digest'])}")
            for key in p["members"]:
                print(f"      recipe {key}: + WorkflowRecipeVersion v{p['release_version']} "
                      f"under {components[key]['recipe_id']}")
                devs = authors_line(components[key]["cwl"])
                if devs:
                    print(devs)

    print("\nWORKFLOWS (examples):")
    for key, p in workflow_plan.items():
        if p["status"] == "unchanged":
            print(f"  {key}: unchanged at v{p['current_version']} — no release")
        else:
            verb = "first release" if p["status"] == "new" else "changed"
            why = f" (triggered by {', '.join(p['triggered_by'])})" if p["triggered_by"] else ""
            print(f"  {key}: {verb} — v{p['current_version']} -> v{p['release_version']}{why}")
            print(f"      + WorkflowRecipeVersion v{p['release_version']} under {p['recipe_id']}")
            devs = authors_line(p["cwl"])
            if devs:
                print(devs)

    unbuilt = [r.rsplit("/", 1)[-1] for r, p in image_plan.items() if p["status"] == "not built"]
    if unbuilt:
        print(f"\nERROR: no image built for the current source of: {', '.join(unbuilt)} — a release "
              f"would refuse to run.")
    n_img = sum(p["status"] in ("new", "changed") for p in image_plan.values())
    n_wf = sum(p["status"] in ("new", "changed") for p in workflow_plan.values())
    print(f"\nWould release {n_img} image(s) and {n_wf} workflow(s).")
    print("Dry run: no image tags pushed, no KG nodes created, no manifest write-back, no Release.")


# --------------------------------------------------------------------------------------------------
# Release engine (the side-effecting path). Run against PPD first to validate.
# Does NOT touch git / GitLab Releases — that's the CI wrapper's job.
# --------------------------------------------------------------------------------------------------

def make_client(host):
    """KGClient via service account (EBRAINS_CLIENT_ID/SECRET) if present, else token/device flow."""
    from fairgraph import KGClient
    cid, secret = os.environ.get("EBRAINS_CLIENT_ID"), os.environ.get("EBRAINS_CLIENT_SECRET")
    if cid and secret:
        return KGClient(host=host, client_id=cid, client_secret=secret)
    return KGClient(host=host)


def crane_tag(image_ref, tag):
    subprocess.run(["crane", "tag", image_ref, tag], check=True)


def content_type_for(kind):
    """The CWL openMINDS ContentType instance for a recipe kind (predefined, no KG lookup)."""
    from fairgraph.openminds.core import ContentType
    return (ContentType.application_vnd_commonworkflowlanguage_workflow if kind == "workflow"
            else ContentType.application_vnd_commonworkflowlanguage_cmdline)


def resolve_host_org(client, host_org_id=None):
    """Resolve the file-repository host organization once. Prefer an explicit @id from the manifest
    (deterministic); otherwise search by name. Nodes here are unreleased, so search release_status
    'any'. Best-effort — a miss just leaves repository.hosted_by unset."""
    from fairgraph.openminds.core import Organization
    if host_org_id:
        org = Organization.from_id(host_org_id, client, release_status="any")
        if org is None:
            print(f"  WARNING: host_org_id {host_org_id} not found — repository.hosted_by unset")
        return org
    org = Organization.by_name("EBRAINS", client, release_status="any")
    if org is None:
        print("  WARNING: could not resolve Organization 'EBRAINS' (set defaults.host_org_id to its "
              "@id) — repository.hosted_by unset")
    return org


def cwl_doc_text(cwl_rel):
    """Best-effort short description from a CWL's `label`/`doc` (None if unreadable/absent)."""
    try:
        doc = yaml.safe_load((ROOT / cwl_rel).read_text())
    except Exception:
        return None
    if isinstance(doc, dict):
        text = doc.get("label") or doc.get("doc")
        if isinstance(text, str):
            return text.strip()
    return None


def cwl_authors(cwl_rel):
    """Ordered, de-duplicated (name, identifier) pairs from a CWL's `s:author` block. `identifier`
    is an ORCID IRI or a KG Person @id; entries without one are skipped."""
    try:
        doc = yaml.safe_load((ROOT / cwl_rel).read_text())
    except Exception:
        return []
    authors = doc.get("s:author") if isinstance(doc, dict) else None
    if isinstance(authors, dict):
        authors = [authors]
    elif not isinstance(authors, list):
        authors = []
    out, seen = [], set()
    for entry in authors:
        if not isinstance(entry, dict):
            continue
        ident = entry.get("s:identifier")
        if not ident or ident in seen:
            continue
        seen.add(ident)
        out.append((entry.get("s:name"), ident))
    return out


def split_name(full):
    """Split a display name into (given_name, family_name); family = last whitespace token."""
    parts = (full or "").split()
    if not parts:
        return None, None
    if len(parts) == 1:
        return None, parts[0]
    return " ".join(parts[:-1]), parts[-1]


def find_person(client, identifier, name):
    """Look up (read-only) the Person for an author's `s:identifier` — an ORCID IRI (via its ORCID
    node) or a KG Person @id. Returns None if not found."""
    from fairgraph.openminds.core import ORCID, Person
    try:
        if identifier.startswith("https://orcid.org/"):
            matches = ORCID.list(client, identifier=identifier, release_status="any")
            if matches:
                people = Person.list(client, digital_identifiers=matches[0], release_status="any")
                if people:
                    return people[0]
        elif "/api/instances/" in identifier:
            return Person.from_id(identifier, client, release_status="any")
    except Exception as ex:
        print(f"  WARNING: error resolving developer {name!r} ({identifier}): {ex!r}")
    return None


def resolve_or_create_person(ctx, identifier, name):
    """Resolve an author's `s:identifier` (an ORCID IRI or a KG Person @id) to a Person, creating a
    new Person (and, for an ORCID id, an ORCID) in ctx.space when none exists. Cached per run; nodes
    actually created are recorded in ctx.created_persons so cleanup can remove exactly what a run made.
    Existing Persons are only linked (referenced by @id) — that writes nothing to their home space."""
    from fairgraph.openminds.core import ORCID, Person
    if identifier in ctx.person_cache:
        return ctx.person_cache[identifier]
    client = ctx.client
    is_orcid = identifier.startswith("https://orcid.org/")
    person = find_person(client, identifier, name)

    if person is None:  # not in the KG — create in the release space
        given, family = split_name(name)
        orcid_node = None
        if is_orcid:
            orcid_node = ORCID(identifier=identifier)
            orcid_node.save(client, space=ctx.space, recursive=False)
        person = Person(given_name=given, family_name=family,
                        digital_identifiers=[orcid_node] if orcid_node else None)
        person.save(client, space=ctx.space, recursive=False)
        ctx.created_persons[identifier] = {"person_id": person.id,
                                           "orcid_id": orcid_node.id if orcid_node else None}
        print(f"  created Person for {name!r} ({identifier}) in '{ctx.space}': {person.id}")
    else:
        print(f"  resolved developer {name!r} ({identifier}) -> {person.id}")

    ctx.person_cache[identifier] = person
    return person


def resolve_developers(ctx, cwl_rel):
    """List of Person nodes for a CWL's authors (each resolved or created); None if the CWL has none."""
    devs = [resolve_or_create_person(ctx, ident, name) for name, ident in cwl_authors(cwl_rel)]
    devs = [d for d in devs if d is not None]
    return devs or None


class ReleaseContext:
    """Shared state for a release run: client, target space, repo URL + tag, date, resolved terms,
    and the Data Proxy bucket the pinned bundle is uploaded to."""

    def __init__(self, client, space, repo_url, tag, rel_date, bucket, host_org_id=None):
        self.client = client
        self.space = space
        self.repo_url = repo_url.rstrip("/")
        self.tag = tag
        self.rel_date = rel_date
        self.bucket = bucket
        # where the pinned bundle for this release lives in the bucket: the API base that individual
        # files hang off, the API listing of the folder (the recipe's FileRepository iri; the bare
        # folder path is not an object, so it 404s), and the web page browsing it (GitLab Release link)
        prefix = f"ewl/releases/{tag}/"
        self.release_base = f"{DATA_PROXY}/{bucket}/ewl/releases/{tag}" if bucket else None
        self.release_listing = f"{DATA_PROXY}/{bucket}?prefix={prefix}" if bucket else None
        self.release_browse = f"{DATA_PROXY_UI}/{bucket}?prefix={prefix}" if bucket else None
        self.host_org = resolve_host_org(client, host_org_id)
        self.person_cache = {}      # identifier -> resolved/created Person (deduped across recipes)
        self.created_persons = {}   # identifier -> {person_id, orcid_id} for nodes created this run


def link_version_to_recipe(client, recipe, version_node, space):
    """Append the new version to the parent recipe's has_versions and persist the recipe. The
    version->recipe edge is stored on the recipe side (hasVersion); fairgraph treats the version's
    is_version_of as a read-only reverse property and does not write it on save, so the recipe must
    be updated explicitly."""
    existing = recipe.has_versions or []
    if not isinstance(existing, (list, tuple)):
        existing = [existing]
    if any(getattr(v, "id", None) == version_node.id for v in existing):
        return  # already linked (idempotent re-run)
    recipe.has_versions = list(existing) + [version_node]
    recipe.save(client, space=space, recursive=False)


def register_version(ctx, recipe_id, key, version, prev_id, cwl_rel, kind, has_part_ids=None):
    """Create a new WorkflowRecipeVersion under recipe_id, populated as fully as the manifest/CWL
    allow (child properties are set directly, not inherited from the recipe). Returns a record of
    every node created this call (the version plus its WebResource and FileRepository)."""
    from fairgraph.openminds.computation import WorkflowRecipe, WorkflowRecipeVersion
    from fairgraph.openminds.controlled_terms import ProductAccessibility
    from fairgraph.openminds.core import FileRepository, WebResource
    from openminds import IRI

    client = ctx.client
    recipe = WorkflowRecipe.from_id(recipe_id, client, release_status="any")
    full_name = getattr(recipe, "full_name", None) or key
    prev = WorkflowRecipeVersion.from_id(prev_id, client, release_status="any") if prev_id else None

    # full_documentation/homepage point at the GitLab source at the tag; the repository points at the
    # durable, digest-pinned bundle uploaded to the Data Proxy bucket (falling back to the repo tree).
    blob_url = f"{ctx.repo_url}/-/blob/{ctx.tag}/{cwl_rel}"
    repo_iri = ctx.release_listing or f"{ctx.repo_url}/-/tree/{ctx.tag}"
    docs = WebResource(iri=IRI(blob_url), content_description=f"CWL recipe source for {key}")
    # one bundle per release, so every version in the run shares this node (same iri): name it after
    # the release, not the recipe
    repository = FileRepository(iri=IRI(repo_iri), name=f"EWL release bundle {ctx.tag}",
                                hosted_by=ctx.host_org)
    docs.save(client, space=ctx.space, recursive=False)
    repository.save(client, space=ctx.space, recursive=False)

    innovation = ("This is the first version of this workflow recipe."
                  if prev is None else f"Released as part of {ctx.tag}.")
    has_parts = None
    if has_part_ids:
        has_parts = [WorkflowRecipeVersion.from_id(i, client, release_status="any") for i in has_part_ids]

    # developers: the CWL's s:author entries, resolved to existing KG Person nodes (by ORCID or KG
    # @id) or created in the release space. Resolved Persons are only linked; created ones are
    # recorded on ctx.created_persons for cleanup.
    developers = resolve_developers(ctx, cwl_rel)

    version_node = WorkflowRecipeVersion(
        full_name=full_name,
        short_name=key,
        description=cwl_doc_text(cwl_rel),
        version_identifier=version,
        version_innovation=innovation,
        is_version_of=recipe,
        is_new_version_of=prev,
        release_date=ctx.rel_date,
        accessibility=ProductAccessibility.free_access,
        format=content_type_for(kind),
        full_documentation=docs,
        homepage=IRI(blob_url),
        repository=repository,
        has_parts=has_parts,
        developers=developers,
    )
    version_node.save(client, space=ctx.space, recursive=False)
    link_version_to_recipe(client, recipe, version_node, ctx.space)
    return {"recipe": key, "recipe_id": recipe_id, "version": version,
            "version_id": version_node.id, "web_resource_id": docs.id,
            "file_repository_id": repository.id}


def pin_cwl_text(text, image_repo, digest, version_id, version, rel_date):
    """Digest-pin the image ref and set s:identifier/s:version/s:dateCreated in a CWL's text."""
    if image_repo:
        text, n = re.subn(re.escape(image_repo) + r":latest", f"{image_repo}@{digest}", text)
        if n != 1:  # never publish a CWL whose image reference wasn't pinned
            raise ValueError(f"expected exactly one {image_repo}:latest to pin, found {n}")
    fields = {"s:identifier": version_id, "s:version": f'"{version}"', "s:dateCreated": f'"{rel_date}"'}
    to_insert = []
    for field, value in fields.items():
        pat = re.compile(rf"^{re.escape(field)}:.*$", re.M)
        if pat.search(text):
            text = pat.sub(f"{field}: {value}", text, count=1)
        else:
            to_insert.append(f"{field}: {value}")
    if to_insert:
        block = "\n".join(to_insert) + "\n\n"
        m = re.search(r"^\$namespaces:", text, re.M)
        text = text[: m.start()] + block + text[m.start():] if m else text.rstrip() + "\n" + block
    return text


def _write_pinned(src, dest, image_repo, digest, version_id, version, rel_date):
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(pin_cwl_text(src.read_text(), image_repo, digest, version_id, version, rel_date))


def _tracked_files(rel_dir):
    """Files git tracks under rel_dir (relative to the repo root), so that local, untracked files
    (e.g. results from a test run) never reach the bundle."""
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", rel_dir],
                         capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f]


def _copy_example_files(cwl_rel, out_dir):
    """Copy the files that accompany an example workflow (e.g. inputs.yaml, a README, sample data)
    into the bundle, unchanged, next to its pinned CWL. Each example lives in its own directory,
    examples/<example>/; CWL files are skipped, as only pinned copies may be published."""
    example_dir = Path(cwl_rel).parent
    if example_dir.parent != Path("examples"):
        return  # not in its own directory: there is nothing that belongs only to this example
    for rel in _tracked_files(example_dir.as_posix()):
        if not rel.endswith(".cwl"):
            dest = out_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dest)


def write_bundle(components, manifest, released_components, released_workflows, out_dir, rel_date):
    """Emit a complete digest-pinned snapshot: every released component + every released workflow.
    Recipes released this run use their freshly-minted identity; the rest use their last_released.
    Each example workflow is accompanied by the other files in its directory (e.g. inputs.yaml),
    and the bundle includes the examples' index, examples/readme.md."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    pinned = set()
    for key, c in components.items():
        if key in released_components:
            r = released_components[key]
            digest, version_id, version, when = r["digest"], r["version_id"], r["version"], rel_date
        else:  # previously released, unchanged this run — keep that version's own release date
            lr = c.get("last_released") or {}
            digest, version_id, version = lr.get("image_digest"), lr.get("version_id"), c["current_version"]
            when = lr.get("release_date") or rel_date
            if not (digest and version_id):
                continue  # never released — can't pin
        _write_pinned(ROOT / c["cwl"], out_dir / c["cwl"], c["image"], digest, version_id, version, when)
        pinned.add(key)

    for key, e in manifest.get("examples", {}).items():
        if key in released_workflows:
            r = released_workflows[key]
            version_id, version, when = r["version_id"], r["version"], rel_date
        else:  # previously released, unchanged this run — keep that version's own release date
            lr = e.get("last_released")
            if not lr:
                continue  # never released
            version_id, version, when = lr["version_id"], e["current_version"], lr.get("release_date") or rel_date
        missing = sorted(workflow_component_refs(ROOT / e["cwl"], components) - pinned)
        if missing:
            sys.exit(f"ERROR: workflow {key} references component(s) with no released pin: {missing}")
        _write_pinned(ROOT / e["cwl"], out_dir / e["cwl"], None, None, version_id, version, when)
        _copy_example_files(e["cwl"], out_dir)
        if (ROOT / "examples/readme.md").exists():
            shutil.copy2(ROOT / "examples/readme.md", out_dir / "examples/readme.md")


def write_back_manifest(released_components, released_workflows, rel_date):
    """Update current_version + last_released in components.yaml in place, preserving comments."""
    try:
        from ruamel.yaml import YAML
        from ruamel.yaml.scalarstring import DoubleQuotedScalarString as DQ
    except ImportError:
        sys.exit("--release needs ruamel.yaml for the manifest write-back: pip install ruamel.yaml")
    yaml_rt = YAML()
    yaml_rt.preserve_quotes = True
    yaml_rt.width = 4096  # don't fold long values (the KG @id URLs) onto continuation lines
    # keep None rendered as `null` (ruamel's default emits an empty value)
    yaml_rt.representer.add_representer(
        type(None), lambda r, d: r.represent_scalar("tag:yaml.org,2002:null", "null"))
    when = DQ(rel_date.isoformat())
    data = yaml_rt.load(MANIFEST.read_text())
    for key, info in released_components.items():
        c = data["components"][key]
        c["current_version"] = DQ(info["version"])
        c["last_released"] = {"version_id": info["version_id"], "release_date": when,
                              "image_digest": info["digest"], "source_tree": info["tree"]}
        c.pop("next_version", None)
    for key, info in released_workflows.items():
        e = data["examples"][key]
        e["current_version"] = DQ(info["version"])
        e["last_released"] = {"version_id": info["version_id"], "release_date": when}
        e.pop("next_version", None)
    with MANIFEST.open("w") as fp:
        yaml_rt.dump(data, fp)


def upload_bundle_to_bucket(out_dir, bucket, tag, token):
    """Upload every file in the bundle to the Data Proxy under ewl/releases/<tag>/<relpath>, reusing
    the two-step PUT (ask the proxy for a signed URL, then PUT the bytes). Returns the folder URL."""
    import requests
    base = f"{DATA_PROXY}/{bucket}/ewl/releases/{tag}"
    headers = {"Authorization": f"Bearer {token}"}
    for path in sorted(p for p in out_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(out_dir).as_posix()
        remote = f"{base}/{rel}"
        r = requests.put(remote, headers=headers)
        r.raise_for_status()
        upload_url = r.json()["url"]
        resp = requests.put(upload_url, data=path.read_bytes())
        resp.raise_for_status()
        print(f"  uploaded {rel}")
    return base


def write_release_record(out_dir, tag, host, space, rel_date, created, bucket_url=None,
                         created_persons=None, browse_url=None):
    """Write a machine-readable record of every KG node created this run, into the bundle. Cleanup
    consumes this for exact, run-scoped deletion (never rediscovering from has_versions, which also
    holds pre-existing versions). `created_persons` are Person/ORCID nodes newly created for
    developer attribution (resolved, pre-existing Persons are not recorded). Returns the record path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    record = {"tag": tag, "host": host, "space": space,
              "release_date": rel_date.isoformat(), "bucket_url": bucket_url, "browse_url": browse_url, "created": created,
              "created_persons": created_persons or []}
    path = out_dir / "release-record.json"
    path.write_text(json.dumps(record, indent=2) + "\n")
    return path


def workflow_part_ids(e, components, released_components):
    """has_parts for a workflow recipe: the version @ids of the component recipes it runs (this
    release's freshly-minted versions, else the components' last released versions)."""
    part_ids = []
    for ref in sorted(workflow_component_refs(ROOT / e["cwl"], components)):
        vid_ref = (released_components.get(ref) or {}).get("version_id") \
            or (components[ref].get("last_released") or {}).get("version_id")
        if vid_ref:
            part_ids.append(vid_ref)
    return part_ids


def preflight(ctx, image_plan, workflow_plan, components, manifest, host_org_id):
    """Check, read-only, everything the release will link to before anything is written: each parent
    WorkflowRecipe, each previous version (is_new_version_of), each pre-existing has_parts version, and
    the host organization. Exits with the full list of problems if any is missing, so a release never
    leaves half-created nodes behind. Also reports authors that would get a new Person (not an error:
    authors genuinely absent from the KG are created, but usually an ORCID just isn't linked yet)."""
    from fairgraph.openminds.computation import WorkflowRecipe, WorkflowRecipeVersion
    client = ctx.client
    to_release = []  # (key, recipe_id, cwl, previous version @id, pre-existing has_parts @ids)
    for p in image_plan.values():
        if p["status"] in ("new", "changed"):
            for key in p["members"]:
                c = components[key]
                to_release.append((key, c["recipe_id"], c["cwl"],
                                   (c.get("last_released") or {}).get("version_id"), []))
    for key, p in workflow_plan.items():
        if p["status"] in ("new", "changed"):
            e = manifest["examples"][key]
            # parts released in this run don't exist yet; only check the pre-existing ones
            releasing = {k for k, *_ in to_release}
            parts = [(components[ref].get("last_released") or {}).get("version_id")
                     for ref in sorted(workflow_component_refs(ROOT / e["cwl"], components))
                     if ref not in releasing]
            parts = [vid for vid in parts if vid]
            to_release.append((key, p["recipe_id"], e["cwl"],
                               (e.get("last_released") or {}).get("version_id"), parts))

    problems = []
    if host_org_id and ctx.host_org is None:
        problems.append(f"host organization {host_org_id} (defaults.host_org_id) not found")
    for key, recipe_id, cwl, prev_id, parts in to_release:
        if WorkflowRecipe.from_id(recipe_id, client, release_status="any") is None:
            problems.append(f"{key}: parent WorkflowRecipe {recipe_id} not found")
        if prev_id and WorkflowRecipeVersion.from_id(prev_id, client, release_status="any") is None:
            problems.append(f"{key}: previous version {prev_id} (last_released) not found")
        for vid in parts:
            if WorkflowRecipeVersion.from_id(vid, client, release_status="any") is None:
                problems.append(f"{key}: has_parts version {vid} not found")
        for name, ident in cwl_authors(cwl):
            if ident not in ctx.person_cache:
                person = find_person(client, ident, name)
                if person is None:
                    print(f"  NOTE: no Person found for author {name!r} ({ident}) — the release "
                          f"will create one in '{ctx.space}'")
                else:
                    ctx.person_cache[ident] = person
    if problems:
        sys.exit("ERROR: pre-flight check failed; nothing has been written:\n  "
                 + "\n  ".join(problems))
    print(f"Pre-flight check passed: {len(to_release)} recipe(s) to release, all KG links resolve.\n")


def do_release(image_plan, workflow_plan, components, manifest, tag, rel_date, out_dir, client, space,
               repo_url, host, bucket, host_org_id=None, tag_images=True, upload_bundle=True):
    ctx = ReleaseContext(client, space, repo_url, tag, rel_date, bucket, host_org_id)
    preflight(ctx, image_plan, workflow_plan, components, manifest, host_org_id)
    run_record = []  # every KG node created this run, for exact cleanup/rollback
    released_components = {}
    for repo, p in image_plan.items():
        if p["status"] not in ("new", "changed"):
            continue
        version, digest = p["release_version"], p["digest"]
        name = repo.rsplit("/", 1)[-1]
        if tag_images:
            print(f"image {name}: tag {short(digest)} as {version}")
            crane_tag(f"{repo}@{digest}", version)
        else:
            print(f"image {name}: (skipping registry tag of {short(digest)} as {version})")
        for key in p["members"]:
            c = components[key]
            prev = (c.get("last_released") or {}).get("version_id")
            rec = register_version(ctx, c["recipe_id"], key, version, prev, c["cwl"], c.get("type", "tool"))
            run_record.append(rec)
            vid = rec["version_id"]
            released_components[key] = {"version": version, "version_id": vid, "digest": digest,
                                        "tree": p["tree"]}
            print(f"  recipe {key}: WorkflowRecipeVersion {version} -> {vid}")

    released_workflows = {}
    for key, p in workflow_plan.items():
        if p["status"] not in ("new", "changed"):
            continue
        version = p["release_version"]
        e = manifest["examples"][key]
        prev = (e.get("last_released") or {}).get("version_id")
        part_ids = workflow_part_ids(e, components, released_components)
        rec = register_version(ctx, p["recipe_id"], key, version, prev, e["cwl"],
                               e.get("type", "workflow"), has_part_ids=part_ids or None)
        run_record.append(rec)
        vid = rec["version_id"]
        released_workflows[key] = {"version": version, "version_id": vid}
        print(f"workflow {key}: WorkflowRecipeVersion {version} -> {vid}")

    write_bundle(components, manifest, released_components, released_workflows, out_dir, rel_date)
    do_upload = upload_bundle and bool(ctx.bucket)
    bucket_url = ctx.release_base if do_upload else None
    record_path = write_release_record(out_dir, tag, host, space, rel_date, run_record, bucket_url,
                                       created_persons=list(ctx.created_persons.values()),
                                       browse_url=ctx.release_browse if do_upload else None)
    if do_upload:
        print(f"\nUploading bundle to bucket '{ctx.bucket}' at ewl/releases/{tag}/ ...")
        upload_bundle_to_bucket(out_dir, ctx.bucket, tag, client.token)
        print(f"Bundle: {ctx.release_browse}")
    elif ctx.bucket:
        print(f"\n(skipping bucket upload; FileRepository still points at {ctx.release_listing})")
    write_back_manifest(released_components, released_workflows, rel_date)
    n = len(released_components) + len(released_workflows)
    print(f"\nReleased {n} recipe version(s). Pinned bundle: {out_dir}. Manifest updated.")
    print(f"Release record ({len(run_record)} recipe version(s) + children): {record_path}")
    if ctx.created_persons:
        print(f"Created {len(ctx.created_persons)} new Person node(s) in '{space}' for developer attribution.")
    print(f"CI next: commit {MANIFEST.name} [skip ci], create tag '{tag}', push, publish Release with the bundle.")


def main():
    ap = argparse.ArgumentParser(description="EWL release tool")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true",
                      help="compute and print the release plan; make no changes")
    mode.add_argument("--release", action="store_true",
                      help="perform the release: tag images, register KG versions, write the pinned "
                           "bundle and the manifest write-back (no git / GitLab Release — that's CI)")
    ap.add_argument("--tag", help="release tag, e.g. release-2026.06.30 (required with --release)")
    ap.add_argument("--host", default=None, help="KG host override (default: manifest defaults.kg_host)")
    ap.add_argument("--out-dir", default=None, help="pinned-bundle output dir (default: <repo>/released)")
    ap.add_argument("--skip-image-tag", action="store_true",
                    help="don't tag images in the registry (registry writes are production even when "
                         "--host is PPD); use for KG/bundle/manifest validation against PPD")
    ap.add_argument("--skip-bucket-upload", action="store_true",
                    help="don't upload the bundle to the Data Proxy bucket (the bucket is production); "
                         "use for KG/bundle/manifest validation against PPD")
    args = ap.parse_args()

    manifest = yaml.safe_load(MANIFEST.read_text())
    image_plan, workflow_plan, components = compute_plan(manifest)

    ref_problems = cwl_image_problems(components)
    if args.dry_run:
        print_plan(image_plan, workflow_plan, components)
        if ref_problems:
            print("\nERROR: tool CWLs not referencing their image as :latest — a release would refuse "
                  "to run:\n  " + "\n  ".join(ref_problems))
        return

    if not args.tag:
        ap.error("--release requires --tag")
    if ref_problems:
        sys.exit("ERROR: tool CWLs must reference their image as :latest; nothing has been written:\n  "
                 + "\n  ".join(ref_problems))
    unbuilt = {r: p for r, p in image_plan.items() if p["status"] == "not built"}
    if unbuilt:
        sys.exit("ERROR: no image built for the source at HEAD of: "
                 + ", ".join(f"{r}:src-{p['tree']}" for r, p in unbuilt.items())
                 + " — wait for (or fix) the main pipeline for this commit; nothing has been written")
    defaults = manifest.get("defaults", {})
    host = args.host or defaults.get("kg_host")
    space = defaults.get("kg_space", "computation")
    repo_url = defaults.get("repo_url")
    if not repo_url:
        ap.error("defaults.repo_url is required in components.yaml for --release")
    host_org_id = defaults.get("host_org_id")
    bucket = defaults.get("bucket")
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "released"
    print(f"RELEASE  tag={args.tag}  kg={host}  space={space}  bucket={bucket}  out={out_dir}\n")
    client = make_client(host)
    do_release(image_plan, workflow_plan, components, manifest, args.tag, date.today(), out_dir, client,
               space, repo_url, host, bucket, host_org_id=host_org_id,
               tag_images=not args.skip_image_tag, upload_bundle=not args.skip_bucket_upload)


if __name__ == "__main__":
    main()
