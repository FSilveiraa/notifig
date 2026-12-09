from __future__ import annotations

import types
import typing
from collections.abc import Iterable
from copy import deepcopy
from pathlib import Path
from types import UnionType
from typing import Any, Union

from pydantic import BaseModel
from pydantic.fields import FieldInfo


UNION_ORIGINS = (typing.Union, types.UnionType)

CONTAINER_TYPES = (list, set, frozenset, tuple, dict)

# Not a named kind of value: `Any` and `None` name nothing at all.
UNNAMEABLE = (Any, type(None))


def is_pydantic_model(model: Any) -> bool:
    return isinstance(model, type) and issubclass(model, BaseModel)


def declared_type(annotation: Any) -> Any:
    """The type an annotation declares: `Annotated[X, ...]` and `X | None` both give `X`;
    a list, a dict or a two-type union give the annotation itself.

    Hand it the annotation a rule is written next to, not the attribute's whole
    annotation: `list[Annotated[X, ...]]` is a list, not `X`.
    """
    if hasattr(annotation, "__metadata__"):  # Annotated[X, ...] keeps X first
        annotation = typing.get_args(annotation)[0]
    if typing.get_origin(annotation) in UNION_ORIGINS:
        members = [arg for arg in typing.get_args(annotation) if arg is not type(None)]
        if len(members) == 1:
            return members[0]
    return annotation


def type_name(declared: Any) -> str | None:
    """The word for a declared type in a message: a named kind of value gives its own name
    (`APIType`, `Path`, a NewType, `int`); a container, a union, a `Literal`, `Any`, a
    TypeVar or another `typing` form gives `fallback`."""
    if declared in UNNAMEABLE or typing.get_origin(declared) is not None:
        return None
    if not isinstance(declared, (type, typing.NewType)):
        return None  # a TypeVar, `Self`, `Never`, an instance in slot 0
    return getattr(declared, "__name__", None)


def unwrap_optional(_type: type | FieldInfo) -> tuple[bool, Any]:
    """
    Finds whether `_type` is a union of a type with None.
    Union[X, None] -> (True, X). Anything else -> (False, _type).
    :param _type:
    :return:
    """
    annotation = _type.annotation if isinstance(_type, FieldInfo) else _type
    origin = typing.get_origin(annotation)
    # `X | None` and `Union[X, None]` are the same shape but different objects:
    # PEP 604 gives `types.UnionType`, which is only unified with `typing.Union`
    # from 3.14 on. Both spellings must answer the same here.
    if origin is Union or origin is UnionType:
        non_none = [arg for arg in typing.get_args(annotation) if arg is not type(None)]
        if len(non_none) == 1:
            return (True, non_none[0])
    return (False, annotation)


def absolute_path(value: Any) -> Path:
    return Path(value).expanduser().resolve()


def split_parent_path_and_leaf(path: str) -> tuple[str, str]:
    """
    Splits a path into parent path and leaf name.
    A bare name has an empty parent.
    `"server.host.name"` -> `("server.host", "name")`.
    """
    parent, _delimiter, leaf = path.rpartition(".")
    return parent, leaf


def nested_include(paths: Iterable[str]) -> dict[str, Any]:
    """Fold dotted paths into the nested mapping pydantic's `include` expects.

    `["api.url", "api.key", "interface.tui.theme"]` gives
    `{"api": {"url": True, "key": True}, "interface": {"tui": {"theme": True}}}`,
    where `True` means "everything under this name".

    A path another path already covers is dropped, so `api` beats `api.url` and
    the result never has to hold `True` and a mapping under the same name —
    pydantic cannot read that mix. Paths are folded shortest first, which is what
    makes the wider one win regardless of the order they were given in.
    """
    include: dict[str, Any] = {}
    for path in sorted(paths, key=lambda folded: folded.count(".")):
        *parents, leaf = path.split(".")
        node = include
        for parent in parents:
            if node.setdefault(parent, {}) is True:
                break  # a wider path already claims this subtree
            node = node[parent]
        else:
            node.setdefault(leaf, True)
    return include


def matches_prefix(path: str, prefix: str) -> bool:
    """Whether `path` is `prefix` itself or sits underneath it.

    The boundary is the point: a bare `startswith` makes `interface` match
    `interface_theme`, so an observer subscribed to a section would be woken by
    an unrelated top-level field.
    """
    return path == prefix or path.startswith(f"{prefix}.")


def _merge_lists(low: list, high: list, *, unique: bool) -> list:
    """Takes two lists, merges their elements, optionally filtering out duplicates."""
    items = [*low, *high]
    if not unique:
        return items
    # Equality, not hashing: a config list may hold dicts or lists. These lists are
    # config-sized, so the quadratic scan costs nothing worth optimising for.
    deduped: list = []
    for item in items:
        if item not in deduped:
            deduped.append(item)
    return deduped


def _merge_configs(
        low: Any, high: Any, *, merge_lists: bool, merge_lists_unique: bool = False
) -> Any:
    if isinstance(low, dict) and isinstance(high, dict):
        merged = dict(low)
        for key, value in high.items():
            # Merge if the field exists in both, otherwise take the value from high
            merged[key] = (
                _merge_configs(
                    low=low[key],
                    high=value,
                    merge_lists=merge_lists,
                    merge_lists_unique=merge_lists_unique,
                )
                if key in low
                else value
            )
        return merged
    if merge_lists and isinstance(low, list) and isinstance(high, list):
        return _merge_lists(low, high, unique=merge_lists_unique)
    return high


def merge_configs(
        low: Any, high: Any, *, merge_lists: bool, merge_lists_unique: bool = False
) -> Any:
    """
    Takes two serialized objects sorted by priority, returns a new instance
     with their merged result.
    """
    return _merge_configs(
        low=deepcopy(low),
        high=deepcopy(high),
        merge_lists=merge_lists,
        merge_lists_unique=merge_lists_unique,
    )



