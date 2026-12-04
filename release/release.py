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
# The object store behind the Data Proxy. Published files are referenced here, not via the Data
# Proxy: its file URLs reject HEAD requests (405), which cwltool (schema-salad's check_exists) uses
# to check that a `run:` target exists, so a `run:` pointing at the Data Proxy fails as an
# undefined reference.
OBJECT_STORE = "https://rgw.cscs.ch/ebrains:"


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


def git_blob(path):
    """Git blob id of the file `path` (relative to the repo root) at HEAD, or None if it isn't
    tracked. Used to notice a changed CWL even when its image source is unchanged."""
    return git_tree(path)  # `git rev-parse HEAD:<path>` names blobs and trees alike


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
             "last_tree": lr.get("source_tree"), "image_dir": image_dir(c), "last_cwl_blobs": {}},
        )
        g["members"].append(key)
        g["last_cwl_blobs"][key] = lr.get("cwl_blob")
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
        cwl_blobs = {k: git_blob(components[k]["cwl"]) for k in g["members"]}
        reasons = []
        if g["last_digest"] is None:
            status = "new"                                        # first release ships current
        else:
            if g["last_tree"]:
                if tree != g["last_tree"]:
                    reasons.append("image source changed")
            elif digest != g["last_digest"]:  # released before source trees were recorded
                reasons.append("image changed")
            # A published version is immutable, so a changed CWL needs a new version too. The image
            # is the versioning unit, so any member's CWL change bumps the whole group. (Recipes
            # released before CWL blobs were recorded can't be compared, and don't bump.)
            changed_cwls = [k for k in g["members"]
                            if g["last_cwl_blobs"].get(k) and g["last_cwl_blobs"][k] != cwl_blobs[k]]
            if changed_cwls:
                reasons.append("CWL changed: " + ", ".join(changed_cwls))
            status = "changed" if reasons else "unchanged"
        if status in ("new", "changed") and digest is None:
            status = "not built"   # no :src-<tree> image: the commit's main pipeline hasn't built it
        version = (g["current_version"] if status == "new"
                   else next_release_version(g["current_version"], override) if status == "changed"
                   else None)
        image_plan[repo] = {**g, "tree": tree, "digest": digest, "status": status,
                            "release_version": version, "cwl_blobs": cwl_blobs, "reasons": reasons,
                            "local_changes": has_local_changes(g["image_dir"])}

    changed_components = {m for p in image_plan.values() if p["status"] in ("new", "changed")
                          for m in p["members"]}

    workflow_plan = {}
    for key, e in manifest.get("examples", {}).items():
        triggers = sorted(workflow_component_refs(ROOT / e["cwl"], components) & changed_components)
        override = e.get("next_version") or default_next
        cwl_blob = git_blob(e["cwl"])
        last_blob = (e.get("last_released") or {}).get("cwl_blob")
        cwl_changed = bool(last_blob) and last_blob != cwl_blob
        if e.get("last_released") is None:
            status, version = "new", e["current_version"]
        elif triggers or cwl_changed:
            status, version = "changed", next_release_version(e["current_version"], override)
        else:
            status, version = "unchanged", None
        workflow_plan[key] = {"recipe_id": e["recipe_id"], "status": status, "cwl": e["cwl"],
                              "current_version": e["current_version"], "release_version": version,
                              "triggered_by": triggers, "cwl_changed": cwl_changed,
                              "cwl_blob": cwl_blob}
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
            why = f" ({'; '.join(p['reasons'])})" if p["reasons"] else ""
            print(f"  {name}: {verb} — v{p['current_version']} -> v{p['release_version']}{why}")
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
            whys = ([f"triggered by {', '.join(p['triggered_by'])}"] if p["triggered_by"] else []) \
                + (["CWL changed"] if p["cwl_changed"] else [])
            why = f" ({'; '.join(whys)})" if whys else ""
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


KG_META = "https://core.kg.ebrains.eu/vocab/"   # properties the KG manages itself (space, etc.)


def copy_node(source, target, uri):
    """Copy the KG node `uri` from the `source` client's KG to the `target` client's, with the same
    @id and in the same space, for a dress rehearsal on a KG that lags behind production. The node's
    own properties are copied as they are, including its links to other nodes, which are not followed.
    Returns the node's space, or None if the source doesn't have it."""
    from fairgraph.utility import adapt_namespaces_3to4
    data = source.instance_from_full_uri(uri, use_cache=False, release_status="any")
    if data is None:
        return None
    space = data[KG_META + "meta/space"]
    payload = {k: v for k, v in data.items() if k != "@id" and not k.startswith(KG_META)}
    adapt_namespaces_3to4(payload)  # create_new_instance converts back if the target needs it
    target.create_new_instance(payload, space, instance_id=str(source.uuid_from_uri(uri)))
    target.cache.pop(uri, None)
    return space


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


LIST_ITEM = re.compile(r"(\d+\.|[-*]) ")


def unwrap_paragraphs(text):
    """
    `text` with the lines of each paragraph joined, as a CWL `doc` wraps them in the source:
    paragraphs stay separated by a blank line, and each list item (a line starting "1. ", "- " or
    "* ") starts a new line, e.g. "Two\\nlines.\\n\\n1. an item,\\n   continued" gives
    "Two lines.\\n\\n1. an item, continued".
    """
    paragraphs = []
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        lines = []
        for line in paragraph.splitlines():
            line = line.strip()
            if lines and not LIST_ITEM.match(line):
                lines[-1] += " " + line
            else:
                lines.append(line)
        paragraphs.append("\n".join(lines))
    return "\n\n".join(paragraphs)


def cwl_doc_text(cwl_rel):
    """
    Description of a CWL, for its KG version: its `doc`, falling back to its `label`
    (None if unreadable/absent).

    In CWL, `doc` is a string (possibly multi-line), whose paragraphs are unwrapped (see
    unwrap_paragraphs), or a list of strings, which are concatenated, one per line; `label` is a
    short title, which is often just the recipe's key.
    """
    try:
        doc = yaml.safe_load((ROOT / cwl_rel).read_text())
    except Exception:
        return None
    if not isinstance(doc, dict):
        return None
    for key in ("doc", "label"):
        text = doc.get(key)
        if isinstance(text, list):
            # one line per item, as written
            text = "\n".join(item.strip() for item in text if isinstance(item, str))
        elif isinstance(text, str):
            text = unwrap_paragraphs(text)
        if isinstance(text, str) and text.strip():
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


class PublishURLs:
    """Where a release publishes, under `<bucket>/<prefix>/` (prefix `ewl` for real releases; a
    rehearsal uses its own throwaway prefix, so it never touches the permanent paths):

        <prefix>/components/<recipe-key>/<version>/<file>.cwl   one permanent path per component
                                                                 version, never overwritten
        <prefix>/releases/<tag>/                                 the release's index: its examples
                                                                 (run: targets rewritten to the
                                                                 component URLs), README.md and
                                                                 release-record.json

    `base` is the public URL that published files are referenced and fetched by (the object store;
    see OBJECT_STORE); `api` is the Data Proxy API they are uploaded through.
    """

    def __init__(self, bucket, prefix, tag):
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        self.tag = tag
        self.api = f"{DATA_PROXY}/{bucket}/{self.prefix}" if bucket else None
        base = f"{OBJECT_STORE}{bucket}/{self.prefix}" if bucket else None
        self.base = base
        self.components_base = f"{base}/components" if base else None
        self.release_base = f"{base}/releases/{tag}" if base else None

    def listing(self, rel_dir):
        """API listing of a folder (a folder path itself is not an object, so it 404s): used as a
        FileRepository IRI."""
        return f"{DATA_PROXY}/{self.bucket}?prefix={self.prefix}/{rel_dir}" if self.bucket else None

    def browse(self, rel_dir):
        """The Data Proxy web page for a folder (for people)."""
        return f"{DATA_PROXY_UI}/{self.bucket}?prefix={self.prefix}/{rel_dir}" if self.bucket else None


def component_path(key, version, cwl_rel):
    """A component version's path under the publish prefix."""
    return f"components/{key}/{version}/{Path(cwl_rel).name}"


def example_path(tag, cwl_rel):
    """An example's path under the publish prefix (in the release's tag folder)."""
    return f"releases/{tag}/{cwl_rel}"


class ReleaseContext:
    """Shared state for a release run: client, target space, repo URL + tag, date, resolved terms,
    and the Data Proxy bucket the pinned bundle is uploaded to."""

    def __init__(self, client, space, repo_url, tag, rel_date, bucket, host_org_id=None,
                 publish_prefix="ewl"):
        self.client = client
        self.space = space
        self.repo_url = repo_url.rstrip("/")
        self.tag = tag
        self.rel_date = rel_date
        self.bucket = bucket
        urls = PublishURLs(bucket, publish_prefix, tag)
        self.urls = urls
        # the release's tag folder: the API base its files hang off (and the release record's
        # bucket_url) and the web page browsing it (the GitLab Release link)
        self.release_base = urls.release_base
        self.release_browse = urls.browse(f"releases/{tag}/")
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
    # version's own published folder in the Data Proxy bucket (falling back to the repo tree): a
    # component version's permanent folder, or an example's folder in the release's tag folder.
    blob_url = f"{ctx.repo_url}/-/blob/{ctx.tag}/{cwl_rel}"
    published = (example_path(ctx.tag, cwl_rel) if kind == "workflow"
                 else component_path(key, version, cwl_rel))
    repo_iri = ctx.urls.listing(Path(published).parent.as_posix() + "/") \
        or f"{ctx.repo_url}/-/tree/{ctx.tag}"
    docs = WebResource(iri=IRI(blob_url), content_description=f"CWL recipe source for {key}")
    repository = FileRepository(iri=IRI(repo_iri), name=f"{key} {version}", hosted_by=ctx.host_org)
    docs.save(client, space=ctx.space, recursive=False)
    repository.save(client, space=ctx.space, recursive=False)

    innovation = (f"The first version of this workflow recipe, part of the EBRAINS Workflow Library {ctx.tag}."
                  if prev is None else f"Part of the EBRAINS Workflow Library {ctx.tag}.")
    has_parts = None
    if has_part_ids:
        has_parts = [WorkflowRecipeVersion.from_id(i, client, release_status="any") for i in has_part_ids]

    # developers: the CWL's s:author entries, resolved to existing KG Person nodes (by ORCID or KG
    # @id) or created in the release space. Resolved Persons are only linked; created ones are
    # recorded on ctx.created_persons for cleanup.
    developers = resolve_developers(ctx, cwl_rel)

    version_node = WorkflowRecipeVersion(
        full_name=full_name,
        short_name=f"{key}-{version}",  # e.g. storage-bucket-push-file-0.2; the parent's is just the key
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


def _write_pinned(src, dest, image_repo, digest, version_id, version, rel_date, transform=None):
    dest.parent.mkdir(parents=True, exist_ok=True)
    text = pin_cwl_text(src.read_text(), image_repo, digest, version_id, version, rel_date)
    dest.write_text(transform(text) if transform else text)


RUN_LINE = re.compile(r"^([ \t]*run:[ \t]*)(\S+)[ \t]*$", re.M)


def rewrite_run_targets(text, cwl_rel, components, versions, components_base):
    """Rewrite a workflow's relative `run:` targets to the URLs of the component versions they
    reference: <components_base>/<key>/<version>/<file>.cwl. Resolution is the same as in
    workflow_component_refs(). A `run:` that is already a URL, or an inline process definition, is
    left alone; any other target must be a released component (examples only call published
    components)."""
    cwl_to_key = {c["cwl"]: k for k, c in components.items()}
    base_dir = (ROOT / cwl_rel).parent

    def to_url(m):
        target = m.group(2).strip("'\"")
        if "://" in target or target.startswith("{"):
            return m.group(0)
        try:
            rel = (base_dir / target).resolve().relative_to(ROOT).as_posix()
        except ValueError:
            rel = None
        key = cwl_to_key.get(rel)
        if key is None or key not in versions:
            raise ValueError(f"{cwl_rel}: run: {target} is not a released component")
        return m.group(1) + f"{components_base}/{component_path(key, versions[key], rel)[len('components/'):]}"

    return RUN_LINE.sub(to_url, text)


def _tracked_files(rel_dir):
    """Files git tracks under rel_dir (relative to the repo root), so that local, untracked files
    (e.g. results from a test run) never reach the bundle."""
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", rel_dir],
                         capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f]


def _copy_example_files(cwl_rel, dest_root):
    """Copy the files that accompany an example workflow (e.g. inputs.yaml, a README, sample data)
    into the bundle, unchanged, next to its pinned CWL. Each example lives in its own directory,
    examples/<example>/; CWL files are skipped, as only pinned copies may be published."""
    example_dir = Path(cwl_rel).parent
    if example_dir.parent != Path("examples"):
        return  # not in its own directory: there is nothing that belongs only to this example
    for rel in _tracked_files(example_dir.as_posix()):
        if not rel.endswith(".cwl"):
            dest = dest_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dest)


def write_bundle(components, manifest, released_components, released_workflows, out_dir, rel_date,
                 urls):
    """Write everything the release publishes into out_dir, mirroring the bucket under the publish
    prefix (see PublishURLs):

        components/<key>/<version>/<file>.cwl   every component version in the release, pinned:
                                                those released this run with their new identity, the
                                                others with their last_released one (so their bytes
                                                are identical to what was published before)
        releases/<tag>/examples/...             every released example, pinned, with its run: targets
                                                rewritten to the component URLs, plus the other files
                                                in its directory (e.g. inputs.yaml) and the examples'
                                                index, examples/README.md

    Returns {"components": {key: {version, path}}, "examples": {key: {version, path}}}, paths
    relative to the publish prefix; README.md and release-record.json are written later."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    published = {"components": {}, "examples": {}}
    versions = {}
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
        rel = component_path(key, version, c["cwl"])
        _write_pinned(ROOT / c["cwl"], out_dir / rel, c["image"], digest, version_id, version, when)
        versions[key] = version
        published["components"][key] = {"version": version, "path": rel}

    tag_dir = out_dir / "releases" / urls.tag
    for key, e in manifest.get("examples", {}).items():
        if key in released_workflows:
            r = released_workflows[key]
            version_id, version, when = r["version_id"], r["version"], rel_date
        else:  # previously released, unchanged this run — keep that version's own release date
            lr = e.get("last_released")
            if not lr:
                continue  # never released
            version_id, version, when = lr["version_id"], e["current_version"], lr.get("release_date") or rel_date
        missing = sorted(workflow_component_refs(ROOT / e["cwl"], components) - set(versions))
        if missing:
            sys.exit(f"ERROR: workflow {key} references component(s) with no released pin: {missing}")
        rel = example_path(urls.tag, e["cwl"])
        _write_pinned(ROOT / e["cwl"], out_dir / rel, None, None, version_id, version, when,
                      transform=lambda text, cwl=e["cwl"]: rewrite_run_targets(
                          text, cwl, components, versions, urls.components_base))
        _copy_example_files(e["cwl"], tag_dir)
        if (ROOT / "examples/README.md").exists():
            shutil.copy2(ROOT / "examples/README.md", tag_dir / "examples/README.md")
        published["examples"][key] = {"version": version, "path": rel}
    return published


def write_release_index(out_dir, urls, published, rel_date):
    """README.md in the tag folder: the URL of every component and example version in the release."""
    lines = [f"# EWL release {urls.tag}", "",
             f"Released {rel_date.isoformat()}. Reference a component from your own workflow by its "
             "URL, e.g. `run: <URL>`; the examples show the pattern.", "",
             "## Components", "", "| Component | Version | URL |", "|---|---|---|"]
    lines += [f"| {k} | {v['version']} | {urls.base}/{v['path']} |"
              for k, v in sorted(published["components"].items())]
    lines += ["", "## Examples", "", "| Example | Version | URL |", "|---|---|---|"]
    lines += [f"| {k} | {v['version']} | {urls.base}/{v['path']} |"
              for k, v in sorted(published["examples"].items())]
    path = out_dir / "releases" / urls.tag / "README.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path


def write_release_notes(out_dir, urls, published, new_keys, rel_date):
    """release-notes.md at the top of out_dir (so it is not uploaded): the GitLab Release's
    description, listing the versions new in this release and linking to the full index."""
    new = [(k, v) for kind in ("components", "examples")
           for k, v in sorted(published[kind].items()) if k in new_keys]
    lines = [f"Released {rel_date.isoformat()}. Use a component in your own workflow by its URL "
             f"(`run: <URL>`); the [examples]({urls.browse(f'releases/{urls.tag}/')}) show the pattern.",
             "", "## New or modified in this release", "", "| Recipe | Version | URL |", "|---|---|---|"]
    lines += [f"| {k} | {v['version']} | {urls.base}/{v['path']} |" for k, v in new]
    lines += ["", f"The [release index]({urls.release_base}/README.md) lists every component and "
              "example version in this release, including those unchanged since earlier releases.", "",
              "The source code archives below are the repository at the release commit, whose CWL "
              "files run the `:latest` container images rather than the pinned ones; to use a released "
              "version, use its URL."]
    path = out_dir / "release-notes.md"
    path.write_text("\n".join(lines) + "\n")
    return path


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
                              "image_digest": info["digest"], "source_tree": info["tree"],
                              "cwl_blob": info["cwl_blob"]}
        c.pop("next_version", None)
    for key, info in released_workflows.items():
        e = data["examples"][key]
        e["current_version"] = DQ(info["version"])
        e["last_released"] = {"version_id": info["version_id"], "release_date": when,
                              "cwl_blob": info["cwl_blob"]}
        e.pop("next_version", None)
    with MANIFEST.open("w") as fp:
        yaml_rt.dump(data, fp)


def fetch_public(url):
    """Anonymously GET a published file: its bytes, or None if it doesn't exist."""
    import requests
    r = requests.get(url, timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.content


# served with these content types, so that cwltool doesn't warn, for every file it fetches, that it
# got binary/octet-stream (the object store's default). The charset matters: without one, text/* is
# decoded as ISO-8859-1, which turns UTF-8 characters such as an en dash into characters YAML rejects.
CONTENT_TYPES = {".cwl": "text/yaml; charset=utf-8", ".yaml": "text/yaml; charset=utf-8",
                 ".yml": "text/yaml; charset=utf-8", ".md": "text/markdown; charset=utf-8",
                 ".json": "application/json"}


def content_type(rel):
    return CONTENT_TYPES.get(Path(rel).suffix.lower(), "application/octet-stream")


def upload_bundle_to_bucket(out_dir, urls, token):
    """Upload the bundle, mirroring out_dir under the publish prefix, with the Data Proxy's two-step
    PUT (ask for a signed URL, then PUT the bytes). Components go first, so that example URLs resolve
    as soon as the examples appear. Component versions are immutable: a file that already exists with
    identical bytes is skipped, and one with different bytes stops the upload (never overwritten)."""
    import requests
    headers = {"Authorization": f"Bearer {token}"}

    def put(rel, data):
        r = requests.put(f"{urls.api}/{rel}", headers=headers)
        r.raise_for_status()
        resp = requests.put(r.json()["url"], data=data, headers={"Content-Type": content_type(rel)})
        resp.raise_for_status()

    # check every component before uploading any, so a conflict leaves nothing half-published
    to_upload, conflicts = [], []
    for path in sorted(p for p in (out_dir / "components").rglob("*") if p.is_file()):
        rel = path.relative_to(out_dir).as_posix()
        data = path.read_bytes()
        existing = fetch_public(f"{urls.base}/{rel}")
        if existing == data:
            print(f"  already published {rel}")
        elif existing is not None:
            conflicts.append(f"{urls.base}/{rel}")
        else:
            to_upload.append((rel, data))
    if conflicts:
        sys.exit("ERROR: already published with different content (a component version is never "
                 "overwritten; does this recipe need a new version?); nothing has been uploaded:\n  "
                 + "\n  ".join(conflicts))
    for rel, data in to_upload:
        put(rel, data)
        print(f"  uploaded {rel}")
    for path in sorted(p for p in (out_dir / "releases").rglob("*") if p.is_file()):
        rel = path.relative_to(out_dir).as_posix()
        put(rel, path.read_bytes())
        print(f"  uploaded {rel}")


def check_published_examples(urls, published):
    """Validate each published example from its URL, anonymously, as a user's runner would: this
    fetches the example and every component URL it references."""
    for key, info in sorted(published["examples"].items()):
        url = f"{urls.base}/{info['path']}"
        try:
            out = subprocess.run(["cwltool", "--validate", url], capture_output=True, text=True)
        except FileNotFoundError:
            sys.exit("ERROR: cwltool is needed to check the published examples (pip install cwltool)")
        if out.returncode != 0:
            sys.exit(f"ERROR: published example {key} does not validate from {url}:\n"
                     + (out.stderr or out.stdout)[-2000:])
        print(f"  validated {key} from {url}")


def write_release_record(out_dir, tag, host, space, rel_date, created, bucket_url=None,
                         created_persons=None, browse_url=None, published=None, components_browse_url=None,
                         synced=None):
    """Write a machine-readable record of every KG node created this run, into the bundle. Cleanup
    consumes this for exact, run-scoped deletion (never rediscovering from has_versions, which also
    holds pre-existing versions). `created_persons` are Person/ORCID nodes newly created for
    developer attribution (resolved, pre-existing Persons are not recorded). `synced` are the nodes a
    dress rehearsal copied from production; they mirror production, so cleanup leaves them. Returns
    the record path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    record = {"tag": tag, "host": host, "space": space,
              "release_date": rel_date.isoformat(), "bucket_url": bucket_url, "browse_url": browse_url,
              "components_browse_url": components_browse_url, "published": published or {},
              "created": created, "created_persons": created_persons or [], "synced": synced or []}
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


def preflight(ctx, image_plan, workflow_plan, components, manifest, host_org_id, check_paths=True,
              sync_client=None):
    """Check, read-only, everything the release will link to before anything is written: each parent
    WorkflowRecipe, each previous version (is_new_version_of), each pre-existing has_parts version, and
    the host organization. Exits with the full list of problems if any is missing, so a release never
    leaves half-created nodes behind. Also reports authors that would get a new Person (not an error:
    authors genuinely absent from the KG are created, but usually an ORCID just isn't linked yet).

    With `sync_client` (a dress rehearsal), a missing node is first copied from that client's KG, with
    the same @id; only the nodes that are still missing are problems. This is the one write the check
    makes. Returns the copied nodes, [{"id", "space"}], for the release record."""
    from fairgraph.openminds.computation import WorkflowRecipe, WorkflowRecipeVersion
    from fairgraph.openminds.core import Organization
    client = ctx.client
    synced = []

    def found(cls, uri):
        if cls.from_id(uri, client, release_status="any") is not None:
            return True
        if sync_client is None:
            return False
        space = copy_node(sync_client, client, uri)
        if space is None:
            return False
        synced.append({"id": uri, "space": space})
        print(f"  copied {cls.__name__} {uri} from {sync_client.host} (space '{space}')")
        return cls.from_id(uri, client, release_status="any") is not None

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
        if found(Organization, host_org_id):
            ctx.host_org = Organization.from_id(host_org_id, client, release_status="any")
        else:
            problems.append(f"host organization {host_org_id} (defaults.host_org_id) not found")
    for key, recipe_id, cwl, prev_id, parts in to_release:
        if not found(WorkflowRecipe, recipe_id):
            problems.append(f"{key}: parent WorkflowRecipe {recipe_id} not found")
        if prev_id and not found(WorkflowRecipeVersion, prev_id):
            problems.append(f"{key}: previous version {prev_id} (last_released) not found")
        for vid in parts:
            if not found(WorkflowRecipeVersion, vid):
                problems.append(f"{key}: has_parts version {vid} not found")
        for name, ident in cwl_authors(cwl):
            if ident not in ctx.person_cache:
                person = find_person(client, ident, name)
                if person is None:
                    print(f"  NOTE: no Person found for author {name!r} ({ident}) — the release "
                          f"will create one in '{ctx.space}'")
                else:
                    ctx.person_cache[ident] = person
    # a new component version's permanent path must still be free: published versions are never
    # overwritten, so a taken path means something already published this version
    if check_paths and ctx.urls.base:
        for p in image_plan.values():
            if p["status"] in ("new", "changed"):
                for key in p["members"]:
                    rel = component_path(key, p["release_version"], components[key]["cwl"])
                    if fetch_public(f"{ctx.urls.base}/{rel}") is not None:
                        problems.append(f"{key}: {ctx.urls.base}/{rel} is already published")
    if problems:
        copied = (f"; only the {len(synced)} node(s) copied from {sync_client.host} above"
                  if synced else "")
        sys.exit(f"ERROR: pre-flight check failed; nothing has been written{copied}:\n  "
                 + "\n  ".join(problems))
    if synced:
        print(f"Copied {len(synced)} missing node(s) from {sync_client.host}.")
    print(f"Pre-flight check passed: {len(to_release)} recipe(s) to release, all KG links resolve.\n")
    return synced


def do_release(image_plan, workflow_plan, components, manifest, tag, rel_date, out_dir, client, space,
               repo_url, host, bucket, host_org_id=None, tag_images=True, upload_bundle=True,
               publish_prefix="ewl", sync_client=None):
    ctx = ReleaseContext(client, space, repo_url, tag, rel_date, bucket, host_org_id, publish_prefix)
    do_upload = upload_bundle and bool(ctx.bucket)
    synced = preflight(ctx, image_plan, workflow_plan, components, manifest, host_org_id,
                       check_paths=do_upload, sync_client=sync_client)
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
                                        "tree": p["tree"], "cwl_blob": p["cwl_blobs"][key]}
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
        released_workflows[key] = {"version": version, "version_id": vid, "cwl_blob": p["cwl_blob"]}
        print(f"workflow {key}: WorkflowRecipeVersion {version} -> {vid}")

    published = write_bundle(components, manifest, released_components, released_workflows, out_dir,
                             rel_date, ctx.urls)
    write_release_index(out_dir, ctx.urls, published, rel_date)
    write_release_notes(out_dir, ctx.urls, published, set(released_components) | set(released_workflows),
                        rel_date)
    record_path = write_release_record(
        out_dir / "releases" / tag, tag, host, space, rel_date, run_record,
        ctx.release_base if do_upload else None, created_persons=list(ctx.created_persons.values()),
        browse_url=ctx.release_browse if do_upload else None, published=published,
        components_browse_url=ctx.urls.browse("components/") if do_upload else None, synced=synced)
    if do_upload:
        print(f"\nPublishing to bucket '{ctx.bucket}' under {ctx.urls.prefix}/ ...")
        upload_bundle_to_bucket(out_dir, ctx.urls, client.token)
        print(f"Release index: {ctx.release_browse}")
        print("\nChecking the published examples resolve ...")
        check_published_examples(ctx.urls, published)
    elif ctx.bucket:
        print(f"\n(skipping bucket upload; the bundle is in {out_dir})")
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
    ap.add_argument("--publish-prefix", default="ewl",
                    help="folder in the bucket to publish under (default: ewl). A dress rehearsal uses "
                         "its own throwaway prefix, so it never touches the permanent component paths")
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
    # a release to another KG than production (a dress rehearsal on PPD) copies over from production
    # any node it links to that the other KG lacks
    prod_host = defaults.get("kg_host")
    sync_client = make_client(prod_host) if prod_host and host != prod_host else None
    do_release(image_plan, workflow_plan, components, manifest, args.tag, date.today(), out_dir, client,
               space, repo_url, host, bucket, host_org_id=host_org_id,
               tag_images=not args.skip_image_tag, upload_bundle=not args.skip_bucket_upload,
               publish_prefix=args.publish_prefix, sync_client=sync_client)


if __name__ == "__main__":
    main()
