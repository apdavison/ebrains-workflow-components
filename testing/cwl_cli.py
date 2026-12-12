"""Checks of a tool's CWL file against the command-line interface of the program it runs.

A CWL file and the parser of its script are written separately, and a mismatch between them is
usually silent: a prefix that the script doesn't define, a boolean that the script parses
differently from how CWL passes it, or a default defined differently on both sides. This module
finds such mismatches for scripts that parse their arguments with `argparse` or click, without
running the tool: it builds the command line that a CWL runner would build for a job, and parses
it with the script's own parser.

The tools' unit tests use it inside the tool's image (see docs/developers.md): CI mounts the tool's
directory at `/tool` (`TOOL_DIR`) and this directory at `/testing`, which is on `PYTHONPATH`.
"""

import argparse
import contextlib
import io
import itertools
import os
import re
import runpy
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

import pytest
from ruamel.yaml import YAML

# The directory with the tool's CWL files: CI mounts it at /tool and sets TOOL_DIR; in a checkout,
# it is the parent of the tool's test/ directory, found from the test file (see `tool_dir`).
TOOL_DIR = os.environ.get("TOOL_DIR")


def tool_dir(test_file):
    """The directory with the CWL files of the tool that `test_file` (a unit test) belongs to."""
    return Path(TOOL_DIR) if TOOL_DIR else Path(test_file).resolve().parents[2]


# The program's interface ---------------------------------------------------------------------

@dataclass
class Option:
    """An option of the program. `negative_flags` are click's secondary flags (`--no-x`)."""
    flags: list
    dest: str
    required: bool
    default: object
    is_flag: bool
    negative_flags: list = field(default_factory=list)


@dataclass
class Positional:
    dest: str
    many: bool   # takes one or more values


class Interface:
    """The options and positional arguments of a program, and a function that parses a command
    line into the values the program receives, by destination."""

    def __init__(self, options, positionals, parse):
        self.options = options
        self.positionals = positionals
        self._parse = parse

    def option(self, flag):
        """The option that `flag` sets, and whether it is a negative flag."""
        for option in self.options:
            if flag in option.flags:
                return option, False
            if flag in option.negative_flags:
                return option, True
        return None, False

    def parse(self, argv):
        """The values that the program receives for `argv`. Raises `ParseError` if the program
        would reject it."""
        return self._parse(list(argv))


class ParseError(Exception):
    pass


class _Captured(Exception):
    def __init__(self, parser):
        self.parser = parser


def _capture_parser(executable, module=None):
    """Run `executable` (a Python script), or `module` with `python -m`, until it parses its
    arguments, and return the `argparse.ArgumentParser` or click command that it uses, without
    running anything else."""
    def capture(self, *args, **kwargs):
        raise _Captured(self)

    patches = [mock.patch.object(argparse.ArgumentParser, "parse_args", capture),
               mock.patch.object(argparse.ArgumentParser, "parse_known_args", capture)]
    try:
        import click
    except ImportError:
        pass
    else:
        patches.append(mock.patch.object(click.Command, "main", capture))
    with contextlib.ExitStack() as stack:
        for patch in patches:
            stack.enter_context(patch)
        stack.enter_context(mock.patch.object(sys, "argv", [executable or module]))
        try:
            if module:
                runpy.run_module(module, run_name="__main__", alter_sys=True)
            else:
                runpy.run_path(executable, run_name="__main__")
        except _Captured as captured:
            return captured.parser
    raise RuntimeError(f"{executable or module} didn't parse its arguments with argparse or click")


def _argparse_interface(parser):
    options, positionals = [], []
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction):
            continue
        if action.option_strings:
            options.append(Option(
                flags=list(action.option_strings), dest=action.dest, required=action.required,
                default=action.default, is_flag=action.nargs == 0))
        else:
            positionals.append(Positional(action.dest, many=action.nargs in ("+", "*")))

    def parse(argv):
        stderr = io.StringIO()
        try:
            with contextlib.redirect_stderr(stderr):
                return vars(parser.parse_args(argv))
        except SystemExit:
            # the last line is the error; the usage message before it is long
            raise ParseError(stderr.getvalue().strip().splitlines()[-1]) from None

    return Interface(options, positionals, parse)


def _click_interface(command):
    import click

    def default(param):
        # click 8.3 marks a missing default with a sentinel
        return None if type(param.default).__name__ == "Sentinel" else param.default

    options, positionals = [], []
    for param in command.params:
        if isinstance(param, click.Argument):
            positionals.append(Positional(param.name, many=param.nargs == -1))
        elif isinstance(param, click.Option) and not param.hidden and param.name != "help":
            options.append(Option(
                flags=list(param.opts), dest=param.name, required=param.required,
                default=default(param), is_flag=param.is_flag,
                negative_flags=list(param.secondary_opts)))

    def parse(argv):
        try:
            context = command.make_context(command.name or "program", argv)
        except click.ClickException as error:
            raise ParseError(error.format_message()) from None
        return context.params

    return Interface(options, positionals, parse)


def program_interface(base_command):
    """The interface of the program that a CWL `baseCommand` runs: a Python script on the PATH,
    possibly followed by the names of click subcommands, or `python -m <module>`."""
    base_command = [base_command] if isinstance(base_command, str) else list(base_command)
    if base_command[:2] == ["python", "-m"] and len(base_command) == 3:
        parser = _capture_parser(None, module=base_command[2])
        if not isinstance(parser, argparse.ArgumentParser):
            raise RuntimeError("only argparse is supported with python -m")
        return _argparse_interface(parser)
    executable = shutil.which(base_command[0])
    if executable is None:
        # a script that isn't executable (yet) in a checkout, but is on the Python path
        candidates = [Path(directory) / base_command[0] for directory in sys.path if directory]
        executable = next((str(path) for path in candidates if path.is_file()), None)
    if executable is None:
        raise RuntimeError(f"{base_command[0]} is not on the PATH or the Python path")
    parser = _capture_parser(executable)
    if isinstance(parser, argparse.ArgumentParser):
        if len(base_command) > 1:
            raise RuntimeError("argparse subcommands are not supported")
        return _argparse_interface(parser)
    for name in base_command[1:]:
        parser = parser.commands[name]
    return _click_interface(parser)


# The CWL side --------------------------------------------------------------------------------

def _base_type(cwl_type):
    """The type without `?` or `null`, e.g. `"int"` for `"int?"` or `["null", "int"]`."""
    if isinstance(cwl_type, list):
        types = [t for t in cwl_type if t != "null"]
        return types[0] if len(types) == 1 else types
    if isinstance(cwl_type, str):
        return cwl_type.removesuffix("?")
    return cwl_type


def is_optional(cwl_type):
    if isinstance(cwl_type, list):
        return "null" in cwl_type
    return isinstance(cwl_type, str) and cwl_type.endswith("?")


def is_boolean(cwl_type):
    return _base_type(cwl_type) == "boolean"


def _is_enum(cwl_type):
    return isinstance(cwl_type, dict) and cwl_type.get("type") == "enum"


def _example_type(cwl_type):
    """The type that an example value of an input takes: for a union, such as a number or the
    enum `"None"`, the first type that isn't an enum."""
    base = _base_type(cwl_type)
    if isinstance(base, list):
        return next((t for t in base if not _is_enum(t)), base[0])
    return base


def is_array(cwl_type):
    base = _base_type(cwl_type)
    if isinstance(base, list):
        return any(is_array(t) for t in base)
    return isinstance(base, dict) and base.get("type") == "array" or \
        isinstance(base, str) and base.endswith("[]")


class CWLTool:
    """A CommandLineTool, and the command lines that a CWL runner builds for it."""

    def __init__(self, path, examples=None):
        self.path = Path(path)
        self.examples = dict(examples or {})
        self.cwl = YAML(typ="safe").load(self.path)
        self.inputs = self.cwl.get("inputs", {})
        self.outputs = self.cwl.get("outputs", {})
        self.base_command = self.cwl["baseCommand"]

    def binding(self, name):
        return self.inputs[name].get("inputBinding")

    def prefixed_inputs(self):
        """{prefix: input name} of the inputs given as options."""
        return {self.binding(name)["prefix"]: name for name in self.inputs
                if self.binding(name) and "prefix" in self.binding(name)}

    def positional_inputs(self):
        """The inputs given as positional arguments, in the order of the command line."""
        names = [name for name in self.inputs
                 if self.binding(name) is not None and "prefix" not in self.binding(name)]
        return sorted(names, key=lambda name: (self.binding(name).get("position", 0), name))

    def argument_prefixes(self):
        """The options set by `arguments`, which aren't inputs."""
        prefixes = []
        for argument in self.cwl.get("arguments", []):
            if isinstance(argument, dict):
                if "prefix" in argument:
                    prefixes.append(argument["prefix"])
            elif str(argument).startswith("-"):
                prefixes.append(str(argument))
        return prefixes

    def _work_dir_listing(self):
        listing = []
        for section in ("requirements", "hints"):
            requirement = self.cwl.get(section, {}).get("InitialWorkDirRequirement", {})
            listing += [entry for entry in requirement.get("listing", []) if isinstance(entry, dict)]
        return listing

    def working_files(self):
        """The names of the files that InitialWorkDirRequirement creates."""
        return [entry["entryname"] for entry in self._work_dir_listing() if "entryname" in entry]

    def working_directories(self):
        """The inputs that name an empty directory that InitialWorkDirRequirement creates, with an
        entry such as `$({class: 'Directory', basename: inputs.<input>, listing: []})`."""
        pattern = re.compile(r"class:\s*['\"]Directory['\"],\s*basename:\s*inputs\.(\w+)")
        return [match.group(1) for entry in self._work_dir_listing()
                for match in [pattern.search(str(entry.get("entry", "")))] if match]

    def command_line(self, job):
        """The arguments (after `baseCommand`) that a CWL runner passes for `job`, a dict of input
        values. Supports the features the tools use: `arguments`, positions, prefixes, booleans
        and arrays."""
        parts = []
        for index, argument in enumerate(self.cwl.get("arguments", [])):
            if isinstance(argument, dict):
                value = [argument["prefix"], str(argument["valueFrom"])] \
                    if "prefix" in argument else [str(argument["valueFrom"])]
                parts.append(((argument.get("position", 0), 0, index), value))
            else:
                parts.append(((0, 0, index), [str(argument)]))
        for name, spec in self.inputs.items():
            binding = spec.get("inputBinding")
            value = job.get(name, spec.get("default"))
            if binding is None or value is None or value is False:
                continue
            prefix = [binding["prefix"]] if "prefix" in binding else []
            if value is True:
                arguments = prefix
            elif isinstance(value, list):
                arguments = prefix + [str(item) for item in value] if value else []
            else:
                arguments = prefix + [str(value)]
            parts.append(((binding.get("position", 0), 1, name), arguments))
        return list(itertools.chain.from_iterable(arguments for _, arguments in sorted(parts)))

    def example_value(self, name, workdir, index):
        """A value for an input, distinct from the values of the other inputs: a file or directory
        that exists in `workdir`, a string or number made from the input's name or `index`, unless
        `examples` gives one (for a program that accepts only some strings)."""
        if name in self.examples:
            return self.examples[name]
        base = _example_type(self.inputs[name]["type"])
        if is_array(base):
            item = base["items"] if isinstance(base, dict) else base.removesuffix("[]")
            return [self._example_scalar(item, f"{name}_{i}", workdir, index + i) for i in range(2)]
        return self._example_scalar(base, name, workdir, index)

    @staticmethod
    def _example_scalar(cwl_type, name, workdir, index):
        if _is_enum(cwl_type):
            return cwl_type["symbols"][-1]
        if cwl_type == "File":
            path = Path(workdir) / name
            path.touch()
            return str(path)
        if cwl_type == "Directory":
            path = Path(workdir) / name
            path.mkdir(exist_ok=True)
            return str(path)
        if cwl_type == "boolean":
            return True
        if cwl_type in ("int", "long"):
            return 7 + index
        if cwl_type in ("float", "double"):
            return 7.25 + index
        return f"{name}-value"

    def required_job(self, workdir):
        """A job that gives only the inputs that have to be given: required inputs without a
        default. A required boolean is given as false."""
        job = {}
        for index, (name, spec) in enumerate(self.inputs.items()):
            if is_optional(spec["type"]) or "default" in spec:
                continue
            job[name] = False if is_boolean(spec["type"]) else \
                self.example_value(name, workdir, index)
        return job


# Checks ------------------------------------------------------------------------------------

class Check:
    """A CWL tool and the interface of the program that it runs.

    `unexposed` lists the options of the program that the CWL file leaves out on purpose, and
    `examples` gives values for inputs whose generated values the program would reject."""

    def __init__(self, cwl_path, workdir, unexposed=(), examples=None):
        self.tool = CWLTool(cwl_path, examples)
        self.interface = program_interface(self.tool.base_command)
        self.workdir = Path(workdir)
        self.unexposed = set(unexposed)
        # the files and directories that the runner creates in the working directory, such as a
        # token file, or an output directory named by an input
        for name in self.tool.working_files():
            (self.workdir / name).write_text("placeholder\n")
        for index, name in enumerate(self.tool.inputs):
            if name in self.tool.working_directories():
                (self.workdir / str(self.tool.example_value(name, self.workdir, index))).mkdir()

    def unknown_prefixes(self):
        """Prefixes of inputs and `arguments` that aren't options of the program."""
        prefixes = list(self.tool.prefixed_inputs()) + self.tool.argument_prefixes()
        return [prefix for prefix in prefixes if self.interface.option(prefix)[0] is None]

    def unbound_options(self):
        """Options of the program that the CWL file doesn't set, except the `unexposed` ones."""
        prefixes = set(self.tool.prefixed_inputs()) | set(self.tool.argument_prefixes())
        return [option.flags[-1] for option in self.interface.options
                if not prefixes & set(option.flags + option.negative_flags)
                and not self.unexposed & set(option.flags)]

    def positional_problems(self):
        """Differences between the positional inputs and the positional arguments."""
        inputs = self.tool.positional_inputs()
        arguments = self.interface.positionals
        if len(inputs) != len(arguments):
            return [f"{len(inputs)} positional inputs ({', '.join(inputs)}) for "
                    f"{len(arguments)} positional arguments "
                    f"({', '.join(a.dest for a in arguments)})"]
        problems = []
        for name, argument in zip(inputs, arguments):
            if is_array(self.tool.inputs[name]["type"]) != argument.many:
                problems.append(f"{name}: an array must be given to an argument that takes "
                                f"several values, and only to one ({argument.dest})")
        return problems

    def option_problems(self):
        """Booleans that aren't flags, values given to flags, options set by several inputs, and
        defaults that differ on both sides or are missing on the CWL side."""
        problems, owners = [], {}
        for prefix, name in self.tool.prefixed_inputs().items():
            spec = self.tool.inputs[name]
            option, _ = self.interface.option(prefix)
            if option is None:
                continue
            owners.setdefault(option.dest, []).append(name)
            if is_boolean(spec["type"]) != option.is_flag:
                problems.append(f"{name}: a boolean input must set a flag ({prefix}), and only "
                                "a boolean input")
            if option.is_flag:
                continue
            if "default" in spec and option.default is not None:
                problems += self._default_problems(name, spec, option)
            if option.required and is_optional(spec["type"]) and "default" not in spec:
                problems.append(f"{name}: optional in the CWL file, but required by the program")
        for dest, names in owners.items():
            if len(names) > 1:
                problems.append(f"{', '.join(names)}: set the same option of the program ({dest})")
        return problems

    def _default_problems(self, name, spec, option):
        """Whether the program receives the same value from the CWL default as from its own
        default. A default on both sides is kept on purpose: the CWL one is recorded in the
        provenance and documents the value; only a difference is a problem. Both values go through
        the program's parser, so e.g. `"True"` and `True`, or `[0]` and `0`, are the same."""
        required = self.tool.required_job(self.workdir)
        try:
            # the runner gives the CWL default when the job doesn't set the input
            with_cwl = self.interface.parse(self.tool.command_line(required))
            without = self.interface.parse(self.tool.command_line({**required, name: None}))
        except ParseError:
            return []   # reported by `required_job_problems` and `delivery_problems`
        received, own = with_cwl.get(option.dest), without.get(option.dest)
        if _is_plain(received) and _is_plain(own):
            same = _same(received, own) or _same(own, received)
        else:
            same = repr(received) == repr(own)
        if same:
            return []
        return [f"{name}: the default in the CWL file ({spec['default']!r}) differs from the "
                f"program's ({option.default!r})"]

    def required_job_problems(self):
        """Whether the program rejects a job with only the required inputs."""
        argv = self.tool.command_line(self.tool.required_job(self.workdir))
        try:
            self.interface.parse(argv)
        except ParseError as error:
            return [f"the program rejects a job with only the required inputs: {error}"]
        return []

    def delivery_problems(self):
        """Inputs whose value doesn't reach the program: for each input, a job with the required
        inputs and that input is parsed, and the program must receive the input's value."""
        problems = []
        required = self.tool.required_job(self.workdir)
        try:
            baseline = self.interface.parse(self.tool.command_line(required))
        except ParseError:
            # every job fails: reported by `required_job_problems`
            return self.required_job_problems()
        positional = dict(zip(self.tool.positional_inputs(), self.interface.positionals))
        prefixed = {name: prefix for prefix, name in self.tool.prefixed_inputs().items()}
        for index, name in enumerate(self.tool.inputs):
            if self.tool.binding(name) is None:
                continue
            value = self.tool.example_value(name, self.workdir, index)
            argv = self.tool.command_line({**required, name: value})
            try:
                parsed = self.interface.parse(argv)
            except ParseError as error:
                problems.append(f"{name}: the program rejects {argv}: {error}")
                continue
            if name in positional:
                dest, expected = positional[name].dest, value
            elif name in prefixed:
                option, negative = self.interface.option(prefixed[name])
                if option is None:
                    continue   # reported by `unknown_prefixes`
                dest = option.dest
                expected = (not negative) if value is True else value
            else:
                continue
            received = parsed.get(dest)
            if _is_plain(received):
                delivered = _same(received, expected)
            elif name in required:
                delivered = received is not None
            else:
                # converted by the program (e.g. to a quantity or an array): it must at least
                # differ from what the program receives without the input
                delivered = repr(received) != repr(baseline.get(dest))
            if not delivered:
                problems.append(f"{name}: the program receives {received!r} for {value!r}")
        return problems

    def duplicated_ids(self):
        """Identifiers used by both an input and an output, which CWL forbids."""
        return sorted(set(self.tool.inputs) & set(self.tool.outputs))


def _is_plain(value):
    """Whether `value` is of a type that `_same` can compare with a value in a job."""
    if isinstance(value, (list, tuple)):
        return all(_is_plain(item) for item in value)
    return value is None or isinstance(value, (str, int, float, bool, Path))


def _same(received, given):
    """Whether the program received the value `given` in the job, after its own conversion, e.g.
    to a Path, a number or a list."""
    if isinstance(given, bool) or received is None:
        return received is given
    if isinstance(given, list):
        return isinstance(received, (list, tuple)) and len(received) == len(given) and \
            all(_same(r, g) for r, g in zip(received, given))
    if isinstance(received, (list, tuple)):
        return len(received) == 1 and _same(received[0], given)
    if isinstance(given, (int, float)):
        try:
            return float(received) == float(given)
        except (TypeError, ValueError):
            return False
    return str(received) == str(given)


# Tests -------------------------------------------------------------------------------------

class CWLChecks:
    """The checks as pytest tests, for each CWL file of a tool. A tool's unit tests subclass it as
    `Test...`, and set:

    - `tool_dir`: `tool_dir(__file__)`;
    - `cwl_files`: the names of the CWL files to check;
    - `unexposed` (optional): {CWL file name: options of the program that it leaves out on
      purpose};
    - `examples` (optional): {CWL file name: {input: value}}, for inputs whose generated value
      (e.g. `"<input>-value"` for a string) the program would reject;
    - `known_problems` (optional): {CWL file name: problems that are known and accepted for now,
      as reported}. A known problem that is no longer found fails `test_known_problems`, so that
      the list is kept up to date."""

    tool_dir = None
    cwl_files = []
    unexposed = {}
    examples = {}
    known_problems = {}

    def pytest_generate_tests(self, metafunc):
        if "cwl_file" in metafunc.fixturenames:
            metafunc.parametrize("cwl_file", self.cwl_files)

    @pytest.fixture
    def check(self, cwl_file, tmp_path, monkeypatch):
        # the runner creates the files of InitialWorkDirRequirement in the working directory
        monkeypatch.chdir(tmp_path)
        return Check(Path(self.tool_dir) / cwl_file, tmp_path, self.unexposed.get(cwl_file, ()),
                     self.examples.get(cwl_file))

    def _assert_none(self, check, problems):
        known = self.known_problems.get(check.tool.path.name, [])
        unexpected = [problem for problem in problems if problem not in known]
        assert not unexpected, "\n".join(unexpected)

    def test_prefixes_are_options(self, check):
        self._assert_none(check, [f"{prefix}: not an option of the program"
                                  for prefix in check.unknown_prefixes()])

    def test_options_are_set(self, check):
        self._assert_none(check, [f"{flag}: not set by the CWL file"
                                  for flag in check.unbound_options()])

    def test_positional_arguments(self, check):
        self._assert_none(check, check.positional_problems())

    def test_options(self, check):
        self._assert_none(check, check.option_problems())

    def test_required_job_parses(self, check):
        self._assert_none(check, check.required_job_problems())

    def test_inputs_reach_the_program(self, check):
        self._assert_none(check, check.delivery_problems())

    def test_input_and_output_ids_are_unique(self, check):
        duplicated = check.duplicated_ids()
        assert not duplicated, f"used by both an input and an output: {', '.join(duplicated)}"

    def test_known_problems(self, check):
        problems = (
            [f"{prefix}: not an option of the program" for prefix in check.unknown_prefixes()]
            + [f"{flag}: not set by the CWL file" for flag in check.unbound_options()]
            + check.positional_problems() + check.option_problems()
            + check.required_job_problems() + check.delivery_problems())
        known = self.known_problems.get(check.tool.path.name, [])
        fixed = [problem for problem in known if problem not in problems]
        assert not fixed, "no longer found, remove from known_problems:\n" + "\n".join(fixed)
