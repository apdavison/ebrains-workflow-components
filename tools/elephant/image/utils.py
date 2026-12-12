import shutil
from datetime import datetime
from pathlib import Path
from os.path import splitext
import tempfile
from typing import List, Optional, Union
import numpy as np
import quantities as pq
import neo
from neo.core.spiketrainlist import SpikeTrainList
from nixio.exceptions.exceptions import InvalidFile


def parse_slice(slice_str: Union[str, int]) -> Union[slice, int]:
    """
    Parse a slice string or integer into a slice object.

    The function also serves as the `type` of index options of an
    `argparse.ArgumentParser`, which reports a `ValueError` as an invalid
    argument value.

    Parameters
    ----------
    slice_str : str or int
        An integer, a string representation of an integer (e.g., '3'), a
        slice string (e.g., '1:5:2'), or 'all'.

    Returns
    -------
    slice or int
        A slice object if the input is a slice string or 'all', or an
        integer if the input is an integer or its string representation.

    Raises
    ------
    ValueError
        If the input string is not a valid integer or slice representation.

    Notes
    -----
    - If the input is 'all', it's treated as ':' (full slice).
    - For slice strings, the format is 'start:stop:step', where:
      * start, stop, and step are optional
      * stop is inclusive, unlike Python's slice behavior, so that a stop
        of -1 selects up to the last element
    - Empty parts in the slice string are treated as None.

    Examples
    --------
    >>> parse_slice('1:5')
    slice(1, 6, None)
    >>> parse_slice('2:-1')
    slice(2, None, None)
    >>> parse_slice('all')
    slice(None, None, None)
    >>> parse_slice('3')
    3
    """
    if isinstance(slice_str, int):
        return slice_str
    elif isinstance(slice_str, str):
        if slice_str == "all":
            slice_str = ":"
        try:
            parts = [int(part) if part else None
                     for part in slice_str.split(":")]
        except ValueError:
            raise ValueError(f"Invalid slice string: {slice_str}")

        # A single integer selects one element
        if len(parts) == 1 and parts[0] is not None:
            return parts[0]
        if len(parts) not in (2, 3):
            raise ValueError(f"Invalid slice string: {slice_str}")

        start, stop, step = parts + [None] * (3 - len(parts))
        # The inclusive stop -1 is the end of the sequence, which a Python
        # slice expresses with None
        if stop is not None:
            stop = None if stop == -1 else stop + 1
        return slice(start, stop, step)
    else:
        return slice_str


def select_data(
    block: neo.core.Block,
    segment_index: Union[int, str] = 0,
    spike_train_index: Optional[Union[int, str]] = None,
    analog_signal_index: Optional[Union[int, str]] = None,
) -> Union[list, SpikeTrainList]:
    """
    Select data from a Neo Block object based on specified indices.

    Parameters
    ----------
    block : neo.core.Block
        The Neo Block object containing the data.
    segment_index : int or str, optional
        Index or slice string for selecting segments. Default is 0.
    spike_train_index : int or str, optional
        Index or slice string for selecting spike trains.
    analog_signal_index : int or str, optional
        Index or slice string for selecting analog signals.

    Returns
    -------
    list or SpikeTrainList
        The selected spike trains or analog signals. An integer index selects
        one object per selected segment, which are returned in one container.
        A range selects several objects per segment, which are returned in
        one container for a single segment, or in a list with one container
        per segment for a range of segments. The container of spike trains
        is a `SpikeTrainList`, and the container of analog signals a list.

    Raises
    ------
    ValueError
        If neither spike_train_index nor analog_signal_index is provided,
        or if the provided indices are out of range.

    Notes
    -----
    This function allows for flexible selection of data from a Neo Block.
    It can return either spike trains or analog signals based on the provided indices.
    The indices can be integers, slice objects, or slice strings (e.g., '1:5').
    """
    if spike_train_index is None and analog_signal_index is None:
        raise ValueError("spike_train or analog_signal index not provided")

    try:
        segments = block.segments[parse_slice(segment_index)]
    except IndexError as e:
        raise ValueError(
            f"Provided segment_index {segment_index} is out of range"
        ) from e

    if spike_train_index is not None:
        single_segment = not isinstance(segments, list)
        if single_segment:
            segments = [segments]
        index = parse_slice(spike_train_index)
        try:
            selected = [segment.spiketrains[index] for segment in segments]
        except IndexError as e:
            raise ValueError(
                f"Provided spike_train_index {spike_train_index} is out of "
                "range"
            ) from e
        # An integer index selects one SpikeTrain per segment
        if isinstance(index, int):
            return SpikeTrainList(items=selected)
        # A range selects one SpikeTrainList per segment
        return selected[0] if single_segment else selected

    try:
        if not isinstance(segments, list):
            analog_signals = segments.analogsignals[
                parse_slice(analog_signal_index)
            ]
            if not isinstance(analog_signals, list):
                return [analog_signals]
            return analog_signals
        return [
            segment.analogsignals[parse_slice(analog_signal_index)]
            for segment in segments
        ]
    except IndexError as e:
        raise ValueError(
            f"Provided analog_signal_index {analog_signal_index} is out of "
            "range"
        ) from e


def _get_blackrock_io(input_file):
    data_full_path, file_ending = splitext(input_file) # TODO: change to Pathlib
    if file_ending == '.nev':
        nsx_to_load = 2
    elif file_ending == '.ns2':
        nsx_to_load = 2
    elif file_ending == '.ns6':
        nsx_to_load = 6
    else:
        raise ValueError('The inputfile is not of the following formats:.nev,.ns2 or .ns6')

    return neo.io.BlackrockIO(filename=data_full_path, nsx_to_load=nsx_to_load)


def _read_nest_block(
    input_file: Union[str, Path],
    t_start: pq.Quantity,
    t_stop: pq.Quantity,
) -> neo.core.Block:
    """
    Read the spike trains of a NEST ASCII spike recorder file into a Block.

    Parameters
    ----------
    input_file : str or Path
        Path to the spike recorder file written by NEST.
    t_start : pq.Quantity
        Start time of the spike trains. `neo.NestIO` requires it.
    t_stop : pq.Quantity
        Stop time of the spike trains. `neo.NestIO` requires it.

    Returns
    -------
    neo.core.Block
        A Block with one Segment that holds one SpikeTrain per neuron that
        spiked between `t_start` and `t_stop`.
    """
    # TODO: use revised IO that can parse the files with header information

    # The current implementation still requires .gdf extension to identify
    # spike train data, although NEST changed recorders output to .dat, which
    # was reserved for analog data in the past. Here, as we are also
    # storing the valid data lines into a temporary file, we also explicitly
    # define the .gdf extension.
    with tempfile.NamedTemporaryFile(mode='w+', suffix=".gdf") as temp_file:
        with open(input_file, 'r') as f:
            for _ in range(3):  # Skip first 3 lines with header
                next(f, None)
            for line in f:
                temp_file.write(line)
            temp_file.flush()

        io = neo.NestIO(temp_file.name)
        # An empty `gid_list` reads the spike trains of all neurons
        block = io.read_block(gid_list=[], t_start=t_start, t_stop=t_stop)
    return block


def load_data(
    input_file: Union[str, Path],
    input_format: Optional[str] = None,
    block_index: Optional[int] = None,
    block_name: Optional[str] = None,
    t_start: Optional[pq.Quantity] = None,
    t_stop: Optional[pq.Quantity] = None,
) -> Union[neo.core.Block, List[neo.core.Block]]:
    """
    Load data from a file using Neo IO classes.

    Parameters
    ----------
    input_file : str or Path
        Path to the input file.
    input_format : str, optional
        Name of the Neo IO class to use for reading the file. If None,
        the function will attempt to determine the format automatically.
    block_index : int, optional
        Index of the block to load if multiple blocks are present.
    block_name : str, optional
        Name of the block to load if multiple blocks are present.
    t_start : pq.Quantity, optional
        Start time of the spike trains read from a NEST spike recorder file.
        Defaults to 0 ms for NestIO input and is ignored for other formats.
    t_stop : pq.Quantity, optional
        Stop time of the spike trains read from a NEST spike recorder file.
        Required for NestIO input and ignored for other formats.

    Returns
    -------
    neo.core.Block or list of neo.core.Block
        The loaded data as a Neo Block object or a list of Block objects.

    Raises
    ------
    ValueError
        If the input format is not supported, if the file and format don't match,
        if both block_index and block_name are provided, if the specified
        block cannot be found, or if t_stop is missing for NestIO input.

    Notes
    -----
    This function uses Neo IO classes to read various neurophysiology file formats.
    If input_format is not specified, it attempts to determine the format automatically.
    Either block_index or block_name can be used to load a specific block, but not both.
    If neither is provided, all blocks are returned.
    A NEST spike recorder file is identified by its header and always yields
    a single Block, so block_index and block_name do not apply to it.
    """
    if input_format is None:
        # NEST recorder files share the .dat extension with several Neo IOs,
        # so they are identified by the header line that NEST writes.
        nest_header = b"# NEST version"
        with open(input_file, "rb") as f:
            if f.read(len(nest_header)) == nest_header:
                input_format = "NestIO"

    if input_format == "NestIO":
        # The spike recorder file does not store the simulation duration, so
        # the stop time must be given. NestIO raises its own error here, but
        # that message swaps the names of t_start and t_stop.
        if t_stop is None:
            raise ValueError(
                "A stop time is required to read a NEST spike recorder file."
            )
        # NEST simulations start at 0 ms
        if t_start is None:
            t_start = 0 * pq.ms
        return _read_nest_block(input_file, t_start, t_stop)

    if input_format is None:
        candidate_io = neo.list_candidate_ios(input_file)
        if candidate_io:
            io_class = candidate_io[0]
            flags = ["ro"] if io_class.__qualname__ == "NixIO" else []
            io = io_class(input_file, *flags)
        else:
            raise ValueError(
                f"Please specify a valid input format, provided: {input_format}"
            )
    else:
        if input_format == "BlackrockIO":
            io = _get_blackrock_io(input_file)
        else:
            flags = ["ro"] if input_format == "NixIO" else []
            try:
                io = getattr(neo.io, input_format)(input_file, *flags)
            except AttributeError:
                raise ValueError(
                    f"Input_format is not supported by neo, provided: {input_format}"
                )
            except InvalidFile:
                raise ValueError(
                    "input_file and input_format do not match, please provide valid file and correct input format"
                )

    if block_index is not None and block_name is not None:
        raise ValueError("Can not load by name and index simultaneously")
    elif block_index is not None:
        try:
            return io.read()[block_index]
        except TypeError:
            raise ValueError(
                "input_file and input_format do not match, please provide valid file and correct input format"
            )
        except IndexError:
            raise ValueError(f"block_index is not valid, provided: {block_index}")
    elif block_name is not None:
        try:
            block = next(
                (block for block in io.read() if block.name == block_name), None
            )
            if not block:
                raise ValueError("No block with block_name found")
            else:
                return block
        except TypeError:
            raise ValueError(
                "input_file and input_format do not match, please provide valid file and correct input format"
            )
    else:
        try:
            return io.read()
        except TypeError:
            raise ValueError(
                "input_file and input_format do not match, please provide valid file and correct input format"
            )


def save_data(
    data: Union[neo.AnalogSignal, neo.SpikeTrain, neo.Block, neo.Segment],
    output_file: Union[str, Path],
    output_format: Optional[str] = None,
    action: str = "new",
    source_file: Optional[Union[str, Path]] = None,
    source_format: Optional[str] = None,
) -> None:
    """
    Save data to a file in a specified format.

    Parameters
    ----------
    data : neo.AnalogSignal, neo.SpikeTrain, neo.Block, or neo.Segment
        The data to be saved.
    output_file : str or pathlib.Path
        The path to the output file.
    output_format : str, optional
        The format to save the data in. Valid options are "NixIO" or "NWBIO".
        If None, the format will try to be inferred from the file extension.
    action : str, optional
        The action to take if the file already exists. Valid options are:
        - "new": Create a new file, raise an error if it already exists.
        - "replace": Replace the Block in the existing file. The other Blocks
          in the file are kept.
        - "update": Write the updated Block to the existing file. The other
          Blocks in the file are kept, and a Block that is not in the file is
          added. Only NIX files can be updated.
        Default is "new".
    source_file : str or pathlib.Path, optional
        File to copy to `output_file` before a "replace" or "update", if
        `output_file` does not exist.
    source_format : str, optional
        Format of `source_file`. If None, it is inferred from the file.

    Raises
    ------
    ValueError
        If the action is invalid, the output format is invalid, the file exists
        and action is "new", the file doesn't exist and action is "replace" or
        "update" without a source file in the output format, the Block is not
        in the file and action is "replace", action is "update" and the output
        format is NWB, or if the output format can't be inferred.

    Notes
    -----
    This function supports saving neo.AnalogSignal, neo.SpikeTrain, neo.Block,
    and neo.Segment objects. For AnalogSignal and SpikeTrain, a new Block and
    Segment are created to contain the data before saving.
    NWB files require the start time of the session, which is the
    `session_start_time` annotation of the Block, or else its recording time.
    If neither is defined, the current time is written.
    Blocks in an existing file are identified by the `nix_name` annotation in
    NIX files, and by name in NWB files. An existing file is rewritten with the
    contents that are read by Neo, except for an "update" of a NIX file, which
    keeps the other contents.
    The signals in an existing NWB file are renamed when it is rewritten.
    Neo does not keep the order of the Blocks and Segments of an NWB file that
    is rewritten with added data, so an "update" of an NWB file is rejected.
    """
    valid_actions = {"new", "replace", "update"}
    valid_output_formats = {"NixIO", "NWBIO"}
    if action not in valid_actions:
        raise ValueError(f"Invalid action: {action}. Valid actions are {valid_actions}")
    if output_format and output_format not in valid_output_formats:
        raise ValueError(
            f"Invalid output format: {output_format}. Valid formats are {valid_output_formats}"
        )
    if output_format is None:
        ext = output_file.suffix.lower()
        if ext == ".nix":
            output_format = "NixIO"
        elif ext == ".nwb":
            output_format = "NWBIO"
        else:
            raise ValueError(
                "Could not infer output format from file extension and none was provided."
            )
    # Neo reorders the Blocks and Segments of an NWB file with added data
    if action == "update" and output_format == "NWBIO":
        raise ValueError("Action 'update' is not supported for NWB files.")

    if action == "new" and output_file.exists():
        raise ValueError(f"File {output_file} already exists and action is 'new'.")
    elif action != "new" and not output_file.exists():
        if source_file is None:
            raise ValueError(
                f"File {output_file} does not exist and action is '{action}'."
            )
        if source_format is None:
            source_format = neo.list_candidate_ios(source_file)[0].__name__
        if source_format != output_format:
            raise ValueError(
                f"Action '{action}' requires the input and output files to "
                f"have the same format, provided: {source_format} and "
                f"{output_format}"
            )

    if isinstance(data, (neo.AnalogSignal, neo.SpikeTrain)):
        saved_block = neo.Block()
        segment = neo.Segment()
        if isinstance(data, neo.AnalogSignal):
            segment.analogsignals.append(data)
        if isinstance(data, neo.SpikeTrain):
            segment.spiketrains.append(data)
        saved_block.add(segment)
    elif isinstance(data, neo.Block):
        saved_block = data
    elif isinstance(data, neo.Segment):
        saved_block = neo.Block()
        saved_block.add(data)

    output_dir = output_file.parent
    if not output_dir.exists():
        output_dir.mkdir(parents=True)

    blocks = [saved_block]
    if action != "new":
        if not output_file.exists():
            shutil.copyfile(source_file, output_file)

        # Find the Block in the file
        blocks = load_data(output_file, input_format=output_format)
        if output_format == "NixIO":
            block_ids = [block.annotations["nix_name"] for block in blocks]
            saved_block_id = saved_block.annotations.get("nix_name")
        else:
            block_ids = [block.name for block in blocks]
            saved_block_id = saved_block.name

        if saved_block_id in block_ids:
            blocks[block_ids.index(saved_block_id)] = saved_block
        elif action == "update":
            blocks.append(saved_block)
        else:
            raise ValueError(
                f"Block is not in file {output_file} and action is 'replace'."
            )

    # All Blocks are written, as writing a single Block changes their order
    if output_format == "NixIO":
        with neo.NixIO(
            output_file, mode="ow" if action in ["replace", "new"] else "rw"
        ) as io:
            io.write_all_blocks(blocks)
    elif output_format == "NWBIO":
        # NWB files require a session start time
        session_start_time = (
            blocks[0].annotations.get("session_start_time")
            or blocks[0].rec_datetime
            or datetime.now().astimezone()
        )
        io = neo.NWBIO(
            output_file, mode="w", session_start_time=session_start_time
        )
        # `write_all_blocks` also closes the file
        io.write_all_blocks(blocks)


def quantity_arg(arg: Optional[str]) -> Optional[pq.Quantity]:
    """
    Convert a string argument to a Quantity object.

    Parameters
    ----------
    arg : str or None
        A string containing a value and a unit, separated by a space.
        For example, "10 mV" or "5 ms".

    Returns
    -------
    pq.Quantity or None
        If arg is not None or an empty string, returns a Quantity object
        with the value and unit specified in the input string.
        If arg is None or an empty string, returns None.

    Raises
    ------
    ValueError
        If the input string cannot be parsed into a value and a unit.

    Examples
    --------
    >>> quantity_arg("10 mV")
    array(10.) * mV
    >>> quantity_arg("5 ms")
    array(5.) * ms
    >>> quantity_arg(None)
    None
    >>> quantity_arg("")
    None
    """
    if not arg:
        return None
    value, unit = arg.split(" ")
    return pq.Quantity(float(value), units=unit)


def prepare_data(
    old_block: Optional[neo.Block],
    analog_signal: Optional[List[neo.AnalogSignal]] = None,
    spike_train: Optional[List[neo.SpikeTrain]] = None,
    action: Optional[str] = None,
    segment_index: int = 0,
) -> neo.Block:
    """
    Prepare data for saving or updating a Neo Block.

    Parameters
    ----------
    old_block : neo.Block or None
        Existing Neo Block to be updated. Required for 'replace' and 'update'
        actions, which modify it.
    analog_signal : list of neo.AnalogSignal or None, optional
        List of AnalogSignals to be added or used for replacement.
    spike_train : list of neo.SpikeTrain or None, optional
        List of SpikeTrains to be added or used for replacement.
    action : {'new', 'replace', 'update'}, optional
        Action to perform on the data:
        - 'new': Create a new Block with provided data.
        - 'replace': Replace all data in the existing Block. The Block has a
          single Segment with the provided data.
        - 'update': Add new data to a Segment of the existing Block, after its
          existing data.
    segment_index : int, optional
        Index of the Segment in the existing Block that is the source of the
        provided data. Default is 0.

    Returns
    -------
    neo.Block
        The resulting Neo Block after applying the specified action.

    Raises
    ------
    ValueError
        If an invalid action is provided, no data is provided, or if the action
        is incompatible with the provided data.

    Notes
    -----
    At least one of `analog_signal` or `spike_train` must be provided.
    """
    if action not in {"new", "replace", "update"}:
        raise ValueError("Invalid action. Valid options are 'new', 'replace', 'update'.")
    if (analog_signal is None or len(analog_signal) == 0) and (
        spike_train is None or len(spike_train) == 0
    ):
        raise ValueError("At least one data element must be provided.")

    # The data may have the identifier in the NIX file of the object from which
    # they were computed, which would not be written again to the same file
    for data in (*(analog_signal or []), *(spike_train or [])):
        data.annotations = {
            key: value for key, value in data.annotations.items()
            if key != "nix_name"
        }

    if action == "new":
        new_block = neo.Block()
        if old_block is not None:
            # Keep the start time of the session, required by NWB files
            new_block.rec_datetime = old_block.rec_datetime
            if "session_start_time" in old_block.annotations:
                new_block.annotate(
                    session_start_time=old_block.annotations[
                        "session_start_time"
                    ]
                )
        new_segment = neo.Segment()
        new_block.segments.append(new_segment)
        if analog_signal:
            new_block.segments[0].analogsignals.extend(analog_signal)
        if spike_train:
            new_block.segments[0].spiketrains.extend(spike_train)
        return new_block

    segment = old_block.segments[segment_index]
    if action == "replace":
        # The Groups refer to the replaced data
        old_block.groups = []
        segment = neo.Segment(
            name=segment.name,
            description=segment.description,
            **segment.annotations,
        )
        old_block.segments = [segment]
    if analog_signal:
        segment.analogsignals.extend(analog_signal)
    if spike_train:
        segment.spiketrains.extend(spike_train)
    return old_block


def save_arrays(output_file: Path, **arrays: np.ndarray) -> None:
    """
    Save arrays to an uncompressed NumPy `.npz` file.

    Parameters
    ----------
    output_file : pathlib.Path
        Path of the output file. Its parent directories are created if they
        do not exist.
    **arrays : np.ndarray
        Arrays to save, each stored under the name of its keyword.

    Notes
    -----
    The file is written through an open file handle, so that `np.savez`
    does not append the `.npz` suffix to an `output_file` with another
    suffix.
    """
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "wb") as f:
        np.savez(f, **arrays)
