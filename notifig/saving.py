from __future__ import annotations

import os
import tempfile
from collections.abc import Iterable
from os import PathLike
from pathlib import Path
from typing import Any

import anyconfig

from .utils import absolute_path, merge_configs


def _parent_and_leaf_name_of(data: dict, path: str) -> tuple[dict | None, str]:
    """Finds the parent and leaf name of the given path in `data`."""
    *parents, leaf = path.split(".")
    node = data
    for parent in parents:
        child = node.get(parent)
        if not isinstance(child, dict):
            return None, leaf
        node = child
    return node, leaf


def _prune_empty(data: dict) -> dict:
    """
    Drops blocks that hold nothing, so removing a section's last entry doesn't leave
    an empty parent.

    `{"plugins": {"alpha": {}}}` becomes `{"plugins": {}}` becomes `{}`, which reads
    back identically: a block with no keys and no block at all mean the same thing.
    """
    pruned = {}
    for key, value in data.items():
        if isinstance(value, dict):
            value = _prune_empty(value)
            if not value:
                continue
        pruned[key] = value
    return pruned


def _without_paths(data: dict[str, Any], paths: Iterable[str]) -> dict[str, Any]:
    """
    Returns a copy of `data` with the leaf of each `path` removed.
    Parents left empty also get deleted.
    """
    for path in paths:
        parent, leaf = _parent_and_leaf_name_of(data, path)
        if parent is not None:
            parent.pop(leaf, None)
    return _prune_empty(data)


def _write_and_replace(data: dict, path: Path) -> None:
    """Writes `data` to `path` through a temp file beside it, then swaps it in.

    `anyconfig.dump` opens its target with mode `"w"`, so a failure halfway through
    (an unserialisable value, a full disk) would leave a truncated config. Writing
    beside the target and `os.replace`-ing keeps the original intact until the new
    document is complete.

    The temp name keeps the target's suffix because the writer is picked by it, and
    `NamedTemporaryFile` supplies the uniqueness: it creates the file with `O_EXCL`
    under a random name, so two writers cannot pick the same one, and it starts at
    `0600` rather than whatever the umask allows.
    """

    with tempfile.NamedTemporaryFile(
        dir=path.parent,  # Who names a kwarg after a built-in??
        prefix=f".{path.stem}.",
        suffix=path.suffix,
        delete_on_close=False,  # NOTE: Windows problem
    ) as temporary:
        temporary.close()  # NOTE: Windows problem
        temp_path = temporary.name
        anyconfig.dump(data, temp_path)
        if path.exists():
            # Keep the file's own permissions, a new tempfile is always 0600
            os.chmod(temp_path, path.stat().st_mode & 0o777)
        os.replace(temp_path, path)


def save_config(
    data: dict,
    path: str | PathLike,
    *,
    remove: list[str] | None = None,
    patch: bool = False,
) -> None:
    path = absolute_path(path)
    if patch:
        try:
            file_data = anyconfig.load(path)
        except FileNotFoundError:
            file_data = {}

        data = merge_configs(
            low=file_data,
            high=data,
            merge_lists=False,  # Patch, don't append
        )
        if remove:
            data = _without_paths(data, remove)

    _write_and_replace(data, path)
