from __future__ import annotations

from typing import Any
from pathlib import Path

import anyconfig
from pydantic import TypeAdapter
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

from ..meta import ConfigDict
from ..utils import absolute_path, merge_configs


FILE_EXTENSIONS: tuple[str, ...] = ("json", "yaml", "yml", "toml", "ini")


# Re-export the error anyconfig raises under our own name.
UnknownFileFormat = anyconfig.UnknownFileTypeError


class ConfigFileSource(PydanticBaseSettingsSource):
    """A pydantic-settings source for the files named by `--config FILE` (repeatable).
    They are read and merged in the order given -- a later file wins, except that
    lists are appended when the config sets `merge_lists_in_files` (deduped if it
    also sets `merge_lists_in_files_unique`, see `load_and_merge_configs`) -- and the
    resolved paths are stored in the `config_files` field."""

    config: ConfigDict

    # Each parsed file, sorted lowest -> highest priority
    documents: dict[Path, dict[str, Any]]

    def __init__(
        self,
        settings_cls: type[BaseSettings],
        field_name: str = "config_files",
    ):
        super().__init__(settings_cls)
        self._field_name = field_name
        self.documents = {}

    # pydantic-settings base-class override
    def get_field_value(self, field, field_name):
        return None, "", False

    def __call__(self) -> dict[str, Any]:
        field = self.settings_cls.model_fields[self._field_name]

        # `current_state` holds what every higher-priority source produced,
        #  already merged in priority order
        found_paths = self.current_state.get(self._field_name)
        # Non-default paths (code, CLI flags, env vars) are required to exist
        required = found_paths is not None
        if found_paths is None:
            found_paths = field.get_default(call_default_factory=True)

        # Parsed by the field's own type: "a,b" from env or CLI, paths from code
        paths = TypeAdapter(field.rebuild_annotation()).validate_python(found_paths)

        # If paths are required and any is missing/not-a-file, raise
        if required and (missing := [path for path in paths if not path.is_file()]):
            raise FileNotFoundError(
                f"Config file(s) not found: {', '.join(map(str, missing))}"
            )

        read_paths = [path for path in paths if path.is_file()]
        # Load files from the filesystem into the document store
        self.documents = {}
        for path in read_paths:
            document = anyconfig.load(path)
            if not isinstance(document, dict):
                raise ValueError(f"{path} is not a dict")
            self.documents[path] = document

        # Merge loaded files by priority into one final config
        merged: dict[str, Any] = {}
        for document in self.documents.values():
            merged = merge_configs(
                low=merged,
                high=document,
                merge_lists=self.config["merge_lists_in_files"],
                merge_lists_unique=self.config["merge_lists_in_files_unique"],
            )

        # TODO: remove once `_origin` holds read files
        merged[self._field_name] = read_paths
        return merged
