"""
Script to convert a CWL provenance Research Object to a JSON file that can be uploaded to the EBRAINS Prov API

Copyright Andrew Davison, CNRS, 2022, 2023, 2025
"""

import argparse
import sys
import os
import re
import json
import subprocess
import time
from pprint import pprint
from datetime import datetime
from rdflib import Graph, RDF, URIRef
from rdflib.namespace import FOAF, PROV, RDFS
from urllib.parse import unquote, urlparse
import requests


DEFAULT_CONTAINER_ENGINE = "docker"


def guess_content_type(file_name):
    # todo: use a KG query to create the lookup
    lookup = {
        ".mat": "application/5-mat",
        ".png": "image/png",
        ".json": "application/json",
        ".pdf": "application/pdf",
        ".py": "text/x-python",
        ".md": "text/markdown",
        ".txt": "text/plain",
        ".html": "text/html",
        ".pkl": "application/vnd.pickle",
        ".nix": "application/vnd.g-node.nix+hdf5",
        ".ns2": "application/vnd.blackrockmicrosystems.neuralsignals.2"
    }
    base, ext = os.path.splitext(file_name)
    return lookup.get(ext, None)

valid_computation_types = ("data transfer", "simulation", "data analysis", "visualization", "optimization")

# keywords of recipes that are a kind of one of the valid computation types
keyword_computation_types = {
    "neuron morphology": "data analysis",
}

def guess_computation_type(label, plan):
    if "https://schema.org/keywords" in plan:
        keywords = plan["https://schema.org/keywords"]
        for ct in valid_computation_types:
            if ct in keywords:
                return ct
        for keyword, ct in keyword_computation_types.items():
            if keyword in keywords:
                return ct
    if "analysis" in label:
        return "data analysis"
    elif "visuali" in label:
        return "visualization"
    else:
        return None


def get_container_engine_version(container_engine=DEFAULT_CONTAINER_ENGINE):
    proc = subprocess.run([container_engine, "--version"], check=True, capture_output=True, text=True)
    match = re.match(r"version (?P<version>[0-9\.]+), build \w+", proc.stdout)
    if match:
        return match["version"]


def get_software_version_from_container(image, command_name, container_engine=DEFAULT_CONTAINER_ENGINE):
    cmd = [container_engine, "run", "-it", str(image), command_name, "--version"]
    proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
    match = re.match(fr"\w+ (?P<version>[0-9\.]+)", proc.stdout)
    if match:
        return match["version"]


def get_container_system_info(container_engine=DEFAULT_CONTAINER_ENGINE):
    cmd = [container_engine, "system", "info", "--format", "'{{json .}}'"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    data = json.loads(proc.stdout[1:-2])
    if container_engine == "docker":
        return {
            key: data[key]
            for key in ("KernelVersion", "OperatingSystem", "OSType", "Architecture", "NCPU", "MemTotal")
        }
    elif container_engine == "podman":
        h = data["host"]
        return {
            "KernelVersion": h["kernel"],
            "OperatingSystem": f"{h['distribution']['distribution']} {h['distribution']['version']}",
            "OSType": h["os"],
            "Architecture": h["arch"],
            "NCPU": h["cpus"],
            "MemTotal": h["memTotal"]

        }
    else:
        raise ValueError("Only 'docker' and 'podman' supported for now")
    return data


def get_image_architecture(image, container_engine=DEFAULT_CONTAINER_ENGINE):
    """The architecture an image was built for, which can differ from the host's when the container
    engine runs it under emulation (e.g. an amd64 image on an arm64 Podman machine)."""
    cmd = [container_engine, "image", "inspect", "--format", "{{.Architecture}}", str(image)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def get_python_dependencies(image, container_engine=DEFAULT_CONTAINER_ENGINE):
    cmd = [container_engine, "run", str(image), "pip", "freeze"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    deps = {}
    for line in proc.stdout.splitlines():
        if "==" in line:
            name, ver = line.split("==")
        elif "@" in line:
            name, ver = line.split("@")[0].strip(), "unknown"
        deps[name] = ver
    return deps


def as_cmdline_string(obj):
    if isinstance(obj, list):
        return " ".join(str(item) for item in obj)
    else:
        return str(obj)

def uuid_from_uri(uri):
    if uri is None:
        return None  # e.g. a source (unreleased) CWL, which has no KG identifier
    if uri.startswith("http"):
        return uri.split("/")[-1]
    else:
        return uri


def uuid_from_urn(node):
    """The UUID of a CWLProv node identified as "urn:uuid:<uuid>", or None."""
    node = str(node)
    if node.startswith("urn:uuid:"):
        return node[len("urn:uuid:"):]
    return None


hash_alg_lookup = {
    "sha1": "SHA-1"
}



class File:

    def __init__(self, node, graph, role=None, creation_time=None, dir_name=None):
        self.node = node
        self.g = graph
        self.role = role
        self.creation_time = creation_time
        self.dir_name = dir_name

    def to_json(self, prov_dir):
        entity_value = self.g.value(self.node, URIRef("https://w3id.org/cwl/prov#basename"))
        entity_detail = self.g.value(subject=self.node, predicate=PROV.specializationOf)
        hash_alg, hash_val = str(entity_detail).split(":")[3:5]
        hash =  {
            "algorithm": hash_alg_lookup[hash_alg],
            "value": hash_val
        }
        prov_copy_path = f"{prov_dir}/data/{hash_val[:2]}/{hash_val}"
        file_size = os.stat(prov_copy_path).st_size

        data = {
            "file_name": str(entity_value),
            "hash": hash,
            "size": file_size
        }
        if self.dir_name:
            data["file_name"] = f"{self.dir_name}/{entity_value.value}"
        if self.role:
            data["role"] = self.role
        if self.creation_time:
            data["creation_time"] = self.creation_time
        return data


class Folder:

    def __init__(self, node, graph, parent_dir_name=None):
        self.node = node
        self.g = graph
        if parent_dir_name:
            self.dir_name = os.path.join(parent_dir_name, self._get_folder_name(node))
        else:
            self.dir_name = None

    def _get_folder_name(self, subnode):
        key_entity_pair = list(self.g.subjects(PROV.pairEntity, subnode))[0]
        return list(self.g.objects(key_entity_pair, PROV.pairKey))[0].value

    def to_json(self, prov_dir):
        contents = []
        for _entity in self.g.objects(self.node, PROV.hadMember):
            entity_types = list(self.g.objects(_entity, RDF.type))
            if URIRef("http://purl.org/wf4ever/wf4ever#File") in entity_types:
                _file = File(_entity, self.g, dir_name=self.dir_name)
                contents.append(_file.to_json(prov_dir))
            elif URIRef("http://purl.org/wf4ever/ro#Folder") in entity_types:
                sub_dir_name = self._get_folder_name(_entity)
                if self.dir_name:
                    dir_name = os.path.join(self.dir_name, sub_dir_name)
                else:
                    dir_name = sub_dir_name
                for _member_node in self.g.objects(_entity, PROV.hadMember):
                    sub_entity_types = list(self.g.objects(_member_node, RDF.type))
                    if URIRef("http://purl.org/wf4ever/wf4ever#File") in sub_entity_types:
                        # input/output is a File
                        _file = File(_member_node, self.g, dir_name=dir_name)
                        contents.append(_file.to_json(prov_dir))
                    elif URIRef("http://purl.org/wf4ever/ro#Folder") in sub_entity_types:
                        # input is a Directory
                        "http://www.openarchives.org/ore/terms/isDescribedBy"  # points to an external .ttl file with dir contents
                        "http://www.w3.org/ns/prov#hadDictionaryMember"
                        "http://www.w3.org/ns/prov#hadMember"  # <--- use this
                        "http://www.w3.org/ns/prov#qualifiedGeneration"
                        _folder = Folder(_member_node, self.g, parent_dir_name=dir_name)
                        contents.extend(_folder.to_json(prov_dir))
            else:
                contents.append(
                    self.g.value(_entity, PROV.value).value
                )
        return contents


class Dictionary:

    def __init__(self, node, graph, role=None):
        self.node = node
        self.g = graph
        self.role = role

    def to_json(self, prov_dir=None):
        data = {}
        for _ref in self.g.objects(self.node, PROV.hadDictionaryMember):
            pairent = list(self.g.objects(_ref, PROV.pairEntity))[0]
            key = self.g.value(_ref, PROV.pairKey).value
            value = self.g.value(pairent, PROV.value)
            # a null (e.g. a record field with no value) is recorded as an entity without a value
            data[key] = value.value if value is not None else None
        if self.role:
            data["role"] = self.role
        return data


class Stage:

    def __init__(self, node, graph, prov_dir, sources=None, workflow_step=None):
        self.node = node
        self.g = graph
        self.prov_dir = prov_dir
        self.sources = sources
        self.workflow_step = workflow_step

    def _get_folder_name(self, subnode):
        key_entity_pair = list(self.g.subjects(PROV.pairEntity, subnode))[0]
        return list(self.g.objects(key_entity_pair, PROV.pairKey))[0].value

    @property
    def label(self):
        return str(self.g.value(self.node, RDFS.label))

    @property
    def start_time(self):
        _qstart = self.g.value(self.node, PROV.qualifiedStart)
        return datetime.fromisoformat(self.g.value(_qstart, PROV.atTime))

    @property
    def end_time(self):
        _qend = self.g.value(self.node, PROV.qualifiedEnd)
        return datetime.fromisoformat(self.g.value(_qend, PROV.atTime))

    def _handle_io_object(self, collection, _entity, role, creation_time=None):
        entity_types = list(self.g.objects(_entity, RDF.type))
        if URIRef("http://purl.org/wf4ever/wf4ever#File") in entity_types:
            # input/output is a File
            _file = File(_entity, self.g, role=role, creation_time=creation_time)
            collection.append(_file.to_json(self.prov_dir))
        elif URIRef("http://purl.org/wf4ever/ro#Folder") in entity_types:
            # input is a Directory
            "http://www.openarchives.org/ore/terms/isDescribedBy"  # points to an external .ttl file with dir contents
            "http://www.w3.org/ns/prov#hadDictionaryMember"
            "http://www.w3.org/ns/prov#hadMember"  # <--- use this
            "http://www.w3.org/ns/prov#qualifiedGeneration"
            _folder = Folder(_entity, self.g)
            basename = self.g.value(_entity, URIRef("https://w3id.org/cwl/prov#basename"))
            collection.append({
                "role": role,
                "basename": str(basename) if basename is not None else None,
                "contents": _folder.to_json(self.prov_dir)
            })
        elif URIRef("http://www.w3.org/ns/prov#Dictionary") in entity_types:
            _dict = Dictionary(_entity, self.g, role=role)
            collection.append(_dict.to_json(self.prov_dir))
        elif URIRef("http://www.w3.org/ns/prov#Collection") in entity_types:
            # input/output is a list
            contents = []
            for _sub_entity in self.g.objects(_entity, PROV.hadMember):
                self._handle_io_object(contents, _sub_entity, role=role, creation_time=creation_time)
            collection.append({
                "role": role,
                "value": contents
            })
        else:
            # input/output is a simple type
            value = self.g.value(_entity, PROV.value)
            if value is not None:
                value = value.value
            collection.append({
                "role": role,
                "value": value
            })
        return collection

    @property
    def inputs(self):
        _inputs = []
        roles = set()
        for _qusage in self.g.objects(self.node, PROV.qualifiedUsage):
            role = "#" + str(self.g.value(_qusage, PROV.hadRole)).split("#")[1]
            roles.add(role)
            _entity = self.g.value(_qusage, PROV.entity)
            self._handle_io_object(_inputs, _entity, role=role)
        if self.sources and self.workflow_step:
            _inputs = [self._in_known_order(item) for item in _inputs]
            _inputs.extend(self._unrecorded_inputs(roles))
        return _inputs

    def _in_known_order(self, item):
        """
        A recorded list of plain values (e.g. strings) in its order in the workflow, where that is
        known: CWLProv records a list as an unordered collection. The order is known for a step
        input's default and for a workflow input (from the job); a list from another step's output
        stays in the record's order.
        """
        values = item.get("value")
        if not (isinstance(values, list) and values
                and all(set(sub) == {"role", "value"} for sub in values)):
            return item
        step_input = next((i for i in self.workflow_step["in"] if i["id"] == item["role"]), None)
        if step_input is None or "valueFrom" in step_input:
            return item
        known = None
        if "source" not in step_input:
            known = step_input.get("default")
        elif isinstance(step_input["source"], str):
            known = self.sources.job_value(step_input["source"])
        recorded = [sub["value"] for sub in values]
        if not isinstance(known, list) or sorted(map(repr, known)) != sorted(map(repr, recorded)):
            return item
        return {**item, "value": [{"role": item["role"], "value": v} for v in known]}

    def _unrecorded_inputs(self, recorded_roles):
        """
        The step's inputs that cwltool left out of the record, taken from where the workflow says
        they come from (see Sources).

        cwltool (3.2 and 3.3) doesn't record a File input given by its URL, at the workflow or the
        step level, nor an input merged from several sources (linkMerge).
        """
        _inputs = []
        for step_input in self.workflow_step["in"]:
            role = step_input["id"]
            if role in recorded_roles or "valueFrom" in step_input or "source" not in step_input:
                continue
            source = step_input["source"]
            merged = isinstance(source, list) and (len(source) > 1 or "linkMerge" in step_input)
            sources = source if isinstance(source, list) else [source]
            items = []
            for source_id in sources:
                found = self.sources.resolve(source_id, role)
                if found is None:
                    print(f"Input {role} isn't recorded, and its source {source_id} wasn't found",
                          file=sys.stderr)
                    items = None
                    break
                items.extend(found)
            if items is None:
                continue
            if merged or len(items) > 1:
                _inputs.append({"role": role, "value": items})
            else:
                _inputs.extend(items)
        return _inputs

    @property
    def outputs(self):
        _outputs = []
        for _gen in self.g.subjects(PROV.activity, self.node):
            role = "#" + str(self.g.value(subject=_gen, predicate=PROV.hadRole)).split("#")[1]
            creation_time = self.g.value(subject=_gen, predicate=PROV.atTime)
            _entity= self.g.value(predicate=PROV.qualifiedGeneration, object=_gen)
            self._handle_io_object(_outputs, _entity, role=role, creation_time=creation_time)
        return _outputs

    @property
    def execution(self):
        _associations = self.g.objects(self.node, PROV.wasAssociatedWith)
        execution_items = []
        for _assoc in _associations:
            if PROV.SoftwareAgent in self.g.objects(_assoc, RDF.type):
                process_label = self.g.value(_assoc, RDFS.label)
                process_image = self.g.value(_assoc, URIRef("https://w3id.org/cwl/prov#image"))
            else:
                raise NotImplementedError
            execution_items.append({
                "label": process_label,
                "image": process_image
            })
        return execution_items

    @property
    def plan_id(self):
        _qassoc = list(self.g.objects(self.node, PROV.qualifiedAssociation))[0]
        plan_ref = self.g.value(_qassoc, PROV.hadPlan)
        return "#" + str(plan_ref).split("#")[1]


class Sources:
    """
    Where a workflow's values come from: the workflow's inputs, and the outputs of its steps, as
    recorded (or, for workflow inputs that cwltool doesn't record, as given in the job), so that
    step inputs missing from the record can be filled in.
    """

    def __init__(self, graph, prov_dir, workflow_prospective, job_config):
        self.g = graph
        self.prov_dir = prov_dir
        self.job_config = job_config
        self.workflow_id = workflow_prospective.get("id", "#main")
        # local ID (e.g. "#main/simplify/output_morph" or "#main/epsilon") -> recorded entity
        self.entities = {}
        for run_type in ("ProcessRun", "WorkflowRun"):
            for run in self.g.subjects(RDF.type, URIRef(f"http://purl.org/wf4ever/wfprov#{run_type}")):
                for _gen in self.g.subjects(PROV.activity, run):
                    role = self._local_id(self.g.value(_gen, PROV.hadRole))
                    self.entities[role] = self.g.value(predicate=PROV.qualifiedGeneration, object=_gen)
                for _qusage in self.g.objects(run, PROV.qualifiedUsage):
                    role = self._local_id(self.g.value(_qusage, PROV.hadRole))
                    self.entities.setdefault(role, self.g.value(_qusage, PROV.entity))
        # an output of a step that isn't recorded as a process (an ExpressionTool, recorded without
        # its outputs) may still be recorded as a workflow output, as "#main/primary/<name>"
        for output in workflow_prospective.get("outputs", []):
            name = output["id"].split("/")[-1]
            primary = self.entities.get(f"{self.workflow_id}/primary/{name}")
            source = output.get("outputSource")
            if primary is not None and isinstance(source, str):
                self.entities.setdefault(source, primary)

    @staticmethod
    def _local_id(uri):
        return "#" + str(uri).split("#")[1]

    def job_value(self, source_id):
        """The job's value (primary-job.json) for a workflow input, or None."""
        name = source_id[len(self.workflow_id) + 1:] if source_id.startswith(self.workflow_id + "/") else None
        return self.job_config.get(name) if name is not None else None

    def resolve(self, source_id, role):
        """The items (as from Stage.inputs) for a value from `source_id`, as the input `role`, or None"""
        if source_id in self.entities:
            stage = Stage(None, self.g, self.prov_dir)
            return stage._handle_io_object([], self.entities[source_id], role=role)
        name = source_id[len(self.workflow_id) + 1:] if source_id.startswith(self.workflow_id + "/") else None
        if name is not None and name in self.job_config:
            return [job_value_as_input(self.job_config[name], role)]
        return None


def job_value_as_input(value, role):
    """An input as from Stage.inputs, for a value from the job (primary-job.json)."""
    if isinstance(value, dict) and value.get("class") == "File":
        # given by its URL: recorded by its location, with no checksum, since it wasn't copied
        location = value.get("location") or value.get("path")
        item = {
            "role": role,
            "file_name": value.get("basename") or unquote(location.rstrip("/").split("/")[-1]),
        }
        if location and urlparse(location).scheme in ("http", "https"):
            item["location"] = location
        if "checksum" in value:
            hash_alg, hash_val = value["checksum"].split("$")
            item["hash"] = {"algorithm": hash_alg_lookup[hash_alg], "value": hash_val}
        if "size" in value:
            item["size"] = value["size"]
        return item
    if isinstance(value, list):
        return {"role": role, "value": [job_value_as_input(v, role) for v in value]}
    return {"role": role, "value": value}


def remote_file_output(item, key):
    """
    An output for a remote file record (location, basename, checksum, size, format), as the storage
    components output for each uploaded file. Its content type is guessed from its name, like that
    of every other file: the Prov API only takes openMINDS content types, which the record's
    format (from Python's mimetypes, e.g. "application/x-hdf5") needn't be.
    """
    if item.get("checksum"):
        hash_alg, hash_val = item["checksum"].split("$")
        hash = {"algorithm": hash_alg_lookup[hash_alg], "value": hash_val}
    else:
        hash = None
    return {
        "description": key,
        "file_name": item["basename"],
        "format": guess_content_type(item["basename"]),
        "hash": hash,
        "location": item["location"],
        "size": item["size"]
    }


def io_sort_key(item):
    """Inputs and outputs are listed by file name, then by KG ID (references have no file name)."""
    return (item.get("file_name") or "", item.get("file_id") or "", item.get("location") or "")


def base_command_arguments(base_command):
    """The arguments of the recorded command line that come from the CWL `baseCommand`. A leading
    `python` is left out, as it is recorded as the executable."""
    if base_command == "python":
        return []
    if isinstance(base_command, list) and base_command[0] == "python":
        return list(base_command[1:])  # e.g. ["python", "-m", "package.module"]
    if isinstance(base_command, list):
        return list(base_command)  # e.g. ["morph-tool", "convert", "file"]
    return [base_command]


def get_prov_for_stage(stage, plan_usage, plan_implementation, container_engine=DEFAULT_CONTAINER_ENGINE):
    stage_outputs = stage.outputs
    # A string output named <x>_file_id (as produced by the kg component's download steps) is the KG
    # ID of the registered file that the stage's File output <x> is a local copy of; a list of
    # strings named <x>_file_ids, those of the registered files that the stage's output <x> (a
    # Directory or File list) holds copies of. The stage's inputs are then recorded as references to
    # those files (by ID, see the Prov API's FileReference), rather than being outputs themselves.
    file_ids = {}
    for item in stage_outputs:
        key = item["role"].split("/")[-1]
        if key.endswith("_file_id") and isinstance(item.get("value"), str):
            file_ids[key] = [item["value"]]
        elif key.endswith("_file_ids") and isinstance(item.get("value"), list):
            file_ids[key] = [sub.get("value") for sub in item["value"]
                             if isinstance(sub, dict) and isinstance(sub.get("value"), str)]

    inputs = []
    inputs_json = {}
    def _handle_input_item(item):
        if item["role"].startswith(plan_usage["id"]):
            key = item["role"].split("/")[-1]
        else:
            raise Exception("unexpected")
        if "contents" in item:
            for file_obj in item["contents"]:
                inputs.append({
                    # no description: the file is one node, shared by the stages that use it,
                    # and described where it is produced; the role is the stage's, not the file's
                    "file_name": file_obj["file_name"],
                    "format": guess_content_type(file_obj["file_name"]),
                    "hash": file_obj.get("hash", None),
                    "location": None,  # todo: if possible, figure out public URL
                    "size": file_obj.get("size", None)   # as for hash
                })
            if item.get("basename"):
                inputs_json[key] = item["basename"]  # a Directory is given by its path
        elif "value" in item:
            # could be a model UUID, what else? software?
            # todo: check if the value is a UUID
            if "model" in key:
                inputs.append({"model_version_id": item["value"]})
                inputs_json[key] = item["value"]
            elif key == "dataset_version_uuid" and file_ids:
                # the KG IDs of the downloaded files identify them exactly (see below)
                inputs_json[key] = item["value"]
            elif key == "dataset_version_uuid":
                path_key = None
                for _item in stage.inputs:
                    if "datafile_path" in _item["role"]:
                        path_key = _item["value"]
                        break
                if path_key:
                    inputs.append({
                        "dataset_version_id": item["value"],
                        "datafile_path": path_key
                    })
                else:
                    inputs.append({"dataset_version_id": item["value"]})
                inputs_json[key] = item["value"]
            elif isinstance(item["value"], list):
                subitems = item["value"]
                if subitems and all(set(sub) == {"role", "value"} and not isinstance(sub["value"], (list, dict))
                                    for sub in subitems):
                    # a list of plain values (e.g. strings): one input, with all its values
                    inputs_json[key] = [sub["value"] for sub in subitems]
                else:
                    for subitem in subitems:
                        _handle_input_item(subitem)
            else:
                inputs_json[key] = item["value"]
        elif "file_name" in item:
            inputs.append({
                # no description (see above)
                "file_name": item["file_name"],
                "format": guess_content_type(item["file_name"]),
                "hash": item.get("hash", None),
                "location": item.get("location", None),  # todo: if possible, figure out public URL
                "size": item.get("size", None)   # as for hash
            })
            if key not in inputs_json:
                inputs_json[key] = item["file_name"]
            elif isinstance(inputs_json[key], list):
                inputs_json[key].append(item["file_name"])
            else:
                inputs_json[key] = [inputs_json[key], item["file_name"]]
        else:
            raise Exception("2")
    for item in stage.inputs:
        _handle_input_item(item)
    inputs.extend({"file_id": file_id} for ids in file_ids.values() for file_id in ids)

    outputs = []
    outputs_json = {}
    def _handle_output_item(item):
        if item["role"].startswith(plan_usage["id"]):
            key = item["role"].split("/")[-1]
        else:
            raise Exception("unexpected")
        if "file_name" in item:
            outputs.append({
                "description": key,
                "file_name": item["file_name"],
                "format": guess_content_type(item["file_name"]),
                "hash": item["hash"],
                "location": None,  # todo: if possible, figure out public URL
                "size": item["size"]
            })
        elif "location" in item:
            outputs.append(remote_file_output(item, key))
        else:
            if "contents" in item:
                if isinstance(item["contents"][0], dict):
                    for subitem in item["contents"]:
                        if "file_name" in subitem:
                            outputs.append({
                                "description": key,
                                "file_name": subitem["file_name"],
                                "format": guess_content_type(subitem["file_name"]),
                                "hash": subitem.get("hash", None),
                                "location": None,  # todo: if possible, figure out public URL
                                "size": subitem["size"]
                            })
                else:
                    outputs_json[key] = item["contents"]
            elif "value" in item:
                if isinstance(item["value"], list):
                    for subitem in item["value"]:
                        _handle_output_item(subitem)
                elif isinstance(item["value"], str) and item["value"].startswith("http"):
                    outputs.append({
                        "location": item["value"]
                    })
                outputs_json[key] = item["value"]
            else:
                # a record (see Dictionary) that isn't a remote file, e.g. {"name": ..., "note": None}
                outputs_json[key] = {k: v for k, v in item.items() if k != "role"}
    for item in stage_outputs:
        key = item["role"].split("/")[-1]
        if key in file_ids:
            continue  # already recorded as the stage's inputs
        _handle_output_item(item)

    # A download from a URL (the storage component download_url.cwl), whose input is the URL as a
    # string: the remote file has the same content as its local copy, the File output
    # downloaded_file, so it is recorded as the stage's input, by its URL, with the copy's checksum
    # and size.
    url = inputs_json.get("url")
    if isinstance(url, str) and urlparse(url).scheme in ("http", "https"):
        for output in outputs:
            if output.get("description") == "downloaded_file":
                inputs.append({
                    "file_name": unquote(urlparse(url).path.rstrip("/").split("/")[-1]) or output["file_name"],
                    "format": output["format"],
                    "hash": output["hash"],
                    "location": url,
                    "size": output["size"]
                })

    # command-line arguments
    arg_bindings = {}
    expected_args = []
    for input in sorted([item for item in plan_implementation["inputs"] if "inputBinding" in item],
                        key=lambda item: item["inputBinding"].get("position", 0)):
        # default "position" is 0
        # see https://www.commonwl.org/user_guide/topics/inputs.html#essential-input-parameters
        arg_name = input["id"].split("/")[-1]
        expected_args.append(arg_name)
        arg_bindings[arg_name] = (input["inputBinding"], array_item_binding(input.get("type")))
    provided_args = inputs_json
    if "token" in provided_args:
        provided_args["token"] = "<MASKED SECRET>"
    args = base_command_arguments(plan_implementation["baseCommand"])
    for arg_name in expected_args:
        try:
            arg = provided_args[arg_name]
        except KeyError:
            pass  # for now
        else:
            if arg is None:
                continue  # an optional input that wasn't given: not on the command line
            args.extend(command_line_arguments(arg, *arg_bindings[arg_name]))

    # execution environment
    docker_requirement = [
        item for item in plan_implementation["hints"]
        if item["class"] == "DockerRequirement"
    ][0]
    docker_info = get_container_system_info(container_engine)
    docker_image = docker_requirement.get("dockerPull", docker_requirement.get("dockerImageId"))
    software = [{
        "software_name": "Python",
        "software_version": get_software_version_from_container(docker_image, "python", container_engine)
    }]
    for name, ver in get_python_dependencies(docker_image, container_engine).items():
        software.append({
            "software_name": name,
            "software_version": ver
        })
    configuration = {
        key: docker_info[key]
        for key in ("KernelVersion", "OperatingSystem", "OSType", "Architecture", "NCPU", "MemTotal")
    }
    # the container ran with the image's architecture, which may differ from the host's (emulation)
    configuration["Architecture"] = (get_image_architecture(docker_image, container_engine)
                                     or configuration["Architecture"])
    env = {
        "name": docker_image,
        "hardware": "generic",
        "configuration": configuration,
        "software": software,
        "description": "Docker container"
    }

    return {
        # the ID of the step's run in the CWLProv record, so that uploading the same run again is
        # rejected (400) rather than creating a duplicate
        "id": uuid_from_urn(stage.node),
        "description": plan_implementation.get("label", "no description provided"),  # could also have label from workflow.cwl, which might be more informative
        "end_time": stage.end_time.isoformat(),
        "environment": env,
        "input": sorted(inputs, key=io_sort_key),
        "launch_config": {
            "arguments": args,
            "environment_variables": None,
            "executable": "python"   # todo: it won't always be python - from baseCommand in cwl files?
        },
        "output": sorted(outputs, key=io_sort_key),
        "recipe_id": uuid_from_uri(plan_implementation.get("https://schema.org/identifier", None)),
        "resource_usage": [{
            "value": (stage.end_time - stage.start_time).total_seconds(),
            "units": "second"
        }],
        "start_time": stage.start_time.isoformat(),
        "status": "completed",
        # how to detect if there was an error in the CWL run?
        # I think it only generates the prov directory if it was successful
        "tags": ["cwl"],
        "type": guess_computation_type(stage.label, plan_implementation),  # could also use stage.intent
    }


def array_item_binding(input_type):
    """The `inputBinding` of the items of an array input type (e.g. a prefix before each item),
    or None. The type may be optional (a list with "null")."""
    types = input_type if isinstance(input_type, list) else [input_type]
    for t in types:
        if isinstance(t, dict) and t.get("type") == "array" and isinstance(t.get("inputBinding"), dict):
            return t["inputBinding"]
    return None


def command_line_arguments(value, binding, item_binding=None):
    """
    The command-line arguments for an input `value` with CWL `inputBinding` `binding`, each as a
    separate string, as the program receives them (e.g. ["--order", "4"], not ["--order 4"]).
    For an array whose items have their own binding (`item_binding`, e.g. a prefix before each
    item), the items' arguments follow the array's own prefix, if any.
    See https://www.commonwl.org/v1.2/CommandLineTool.html#CommandLineBinding
    """
    prefix = binding.get("prefix")
    if isinstance(value, list) and not value:
        return []  # an empty array adds nothing, not even its prefix
    if isinstance(value, list) and item_binding is not None:
        values = [arg for item in value for arg in command_line_arguments(item, item_binding)]
        return ([prefix] if prefix else []) + values
    if isinstance(value, bool):
        # a boolean adds its prefix if true, nothing if false
        return [prefix] if (value and prefix) else []
    values = [str(item) for item in value] if isinstance(value, list) else [str(value)]
    if isinstance(value, list) and "itemSeparator" in binding:
        values = [binding["itemSeparator"].join(values)]
    if not prefix:
        return values
    if binding.get("separate", True):
        return [prefix] + values
    return [prefix + values[0]] + values[1:]


def get_workflow_step(workflow_prospective, step_id):
    for workflow_step in workflow_prospective["steps"]:
        if workflow_step["id"] == step_id:
            return workflow_step
    return None


DEFAULT_PROV_API = "https://prov-api.apps.ebrains.eu"


def upload_to_kg(filename, space, base_url=DEFAULT_PROV_API, file_linking=None, timeout=600, interval=5):
    """
    Upload a converted record, then wait until it has been saved.

    The Prov API replies to `POST /workflows/` before saving the record, so the record is read back
    until all its stages are there. Returns True if the record is (or already was) in the KG.
    """
    token = os.environ["EBRAINS_AUTH_TOKEN"]
    auth = {
        "Authorization": f"Bearer {token}"
    }
    base_url = base_url.rstrip("/")
    params = {"space": space}
    if file_linking:
        params["file_linking"] = file_linking

    with open(filename) as fp:
        data = json.load(fp)

    response = requests.post(f"{base_url}/workflows/", params=params, json=data, headers=auth)
    if response.status_code == 400 and "already exists" in response.text:
        # the record's ID is that of the CWL run, so this run has been uploaded before
        print(f"Already uploaded: workflow execution {data.get('id')} exists.")
        return True
    if response.status_code == 422:
        print(f"Upload rejected, the record is not valid for this Prov API ({base_url}): {response.text}\n"
              "Note that referenced recipes, files and datasets must exist in the Knowledge Graph used "
              "by this deployment (production and test KGs hold different nodes).")
        return False
    if response.status_code != 201:
        print(f"Upload failed ({response.status_code}): {response.text}")
        return False

    workflow_id = response.json()["id"]
    print(f"Accepted: workflow execution {workflow_id}. Waiting for it to be saved...")
    expected = len(data.get("stages", []))
    start = time.time()
    while time.time() - start < timeout:
        r = requests.get(f"{base_url}/workflows/{workflow_id}", headers=auth)
        if r.status_code == 200 and len(r.json().get("stages", [])) >= expected:
            print(f"Success. Workflow execution {workflow_id} saved, with {expected} stages "
                  f"({time.time() - start:.0f} s).")
            return True
        time.sleep(interval)
    print(f"Workflow execution {workflow_id} was accepted, but is not readable with all its stages "
          f"after {timeout} s: the save may have failed (see the Prov API logs).")
    return False


# We load the following data from the CWL provenance record:
#   - primary provenance document in JSON-LD format (as an rdflib RDF document)
#   - workflow job parameters (as JSON)
#   - workflow packed CWL file (as JSON)
def main(prov_dir, container_engine, upload_workspace, output_file=None, prov_api=DEFAULT_PROV_API,
         file_linking=None):

    g = Graph()
    g.parse(f"{prov_dir}/metadata/provenance/primary.cwlprov.jsonld")

    with open(f"{prov_dir}/workflow/primary-job.json") as fp:
        job_config = json.load(fp)

    if "token" in job_config:
        job_config["token"] = "<MASKED SECRET>"

    with open(f"{prov_dir}/workflow/packed.cwl") as fp:
        packed_workflow = json.load(fp)

    workflow_stages_retrospective = g.subjects(RDF.type, URIRef("http://purl.org/wf4ever/wfprov#ProcessRun"))
    wf_engine = list(g.subjects(RDF.type, URIRef("http://purl.org/wf4ever/wfprov#WorkflowEngine")))[0]
    workflow_runs = list(g.subjects(RDF.type, URIRef("http://purl.org/wf4ever/wfprov#WorkflowRun")))

    # the following is fine for simple workflows, will need to be rewritten for nested workflows
    if "$graph" in packed_workflow:
        workflow_prospective = [item for item in packed_workflow["$graph"]
                                if item["class"] == "Workflow"][0]
        workflow_stages_prospective = {item["id"]: item for item in packed_workflow["$graph"]
                                    if item["class"] == "CommandLineTool"}
        #workflow_stages_prospective = [workflow_stages_prospective[step["run"]]
        #                              for step in workflow_prospective["steps"]]
    else:
        assert packed_workflow["class"] == "CommandLineTool"
        workflow_prospective = []
        workflow_stages_prospective = {packed_workflow["id"]: packed_workflow}

    #breakpoint()
    prov_report = {
        # the ID of the workflow run in the CWLProv record (see the stage IDs)
        "id": uuid_from_urn(workflow_runs[0]) if workflow_runs else None,
        "configuration": job_config,
        "recipe_id": uuid_from_uri(
            workflow_prospective.get("https://schema.org/identifier", None)
        ),
        "stages": []
    }

    sources = Sources(g, prov_dir, workflow_prospective, job_config) if workflow_prospective else None

    for stage_node in workflow_stages_retrospective:

        stage = Stage(stage_node, g, prov_dir)
        workflow_step = get_workflow_step(workflow_prospective, stage.plan_id)
        stage.sources, stage.workflow_step = sources, workflow_step
        run = workflow_step["run"] if workflow_step else None
        if not isinstance(run, str) or run not in workflow_stages_prospective:
            # e.g. an inline ExpressionTool, which cwltool records without its step name, and which
            # has no container, image or software to record
            print(f"Skipping step {stage.plan_id}: only CommandLineTool steps are recorded", file=sys.stderr)
            continue
        plan = workflow_stages_prospective[run]

        prov_for_stage = get_prov_for_stage(stage, workflow_step, plan, container_engine)
        prov_report["stages"].append(prov_for_stage)

    prov_report["stages"] = sorted(prov_report["stages"], key=lambda s: s["start_time"])


    # written next to the research object, not inside it, so the RO still matches its manifests
    if output_file is None:
        output_file = os.path.normpath(prov_dir) + "_ebrains_prov.json"
    with open(output_file, "w") as fp:
        json.dump(prov_report, fp, indent=2)
        fp.write("\n")

    if upload_workspace:
        upload_to_kg(output_file, upload_workspace, base_url=prov_api, file_linking=file_linking)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="convert_cwlprov_to_ebrains.py",
        description="Upload workflow provenance metadata to EBRAINS",
    )
    parser.add_argument("--container-engine", default=DEFAULT_CONTAINER_ENGINE)
    parser.add_argument("--upload", default=None, metavar="SPACE",
                        help="upload the record to this KG space (e.g. myspace), with the token in $EBRAINS_AUTH_TOKEN")
    parser.add_argument("--prov-api", default=DEFAULT_PROV_API,
                        help=f"base URL of the Prov API to upload to (default: {DEFAULT_PROV_API})")
    parser.add_argument("--file-linking", default=None, choices=["deferred", "immediate", "none"],
                        help="how the Prov API links posted files to files already in the KG "
                             "(default: the API's default, deferred)")
    parser.add_argument("--output", default=None,
                        help="output JSON file (default: <prov_dir>_ebrains_prov.json, next to prov_dir)")
    parser.add_argument("prov_dir")

    args = parser.parse_args()
    main(args.prov_dir, args.container_engine, args.upload, args.output, args.prov_api, args.file_linking)
