from dataclasses import dataclass, field
from os import PathLike
from pathlib import Path
from typing import Any, override

from pydantic import Field, PrivateAttr
from pydantic_settings import (
    BaseSettings,
    CliSettingsSource,
    PydanticBaseSettingsSource,
)

from .annotation import ConfigFiles
from .meta import ConfigDict
from .saving import save_config
from .section.static import ConfigSection
from .sources.dotenv import DotEnvSourceIgnoringUnrelatedKeys
from .sources.file import ConfigFileSource
from .utils import nested_include
from .write.notification import ConfigChange, Deleted


@dataclass
class ConfigOrigin:
    """
    The raw parsed input from each source.
    The order of attributes is the order of priority, highest first.
    """
    init: dict[str, Any] = field(default_factory=dict)
    cli: dict[str, Any] = field(default_factory=dict)
    env: dict[str, Any] = field(default_factory=dict)
    dotenv: dict[Path, dict[str, Any]] = field(default_factory=dict)
    files: dict[Path, dict[str, Any]] = field(default_factory=dict)


class Config(BaseSettings, ConfigSection):
    model_config = ConfigDict(
        cli_avoid_json=True,
        cli_exit_on_error=False,
        cli_kebab_case=True,
        cli_implicit_flags=True,
        cli_enforce_required=False,
        cli_parse_args=True,
        # NOTE: `.env` is picked up by default, pass `env_file=None` to disable.
        # Reasoning: A `.env` is the one file expected to be picked up by default
        #  on any system.
        env_file=".env",
        # Don't raise an exception if a .env contains an unrelated entry
        dotenv_ignore_unrelated=False,
        # If multiple files define the same list field, override them instead of merging
        merge_lists_in_files=False,
        # If merging file lists, do not ignore duplicate entries
        merge_lists_in_files_unique=False,
    )

    # Whether to auto-save the config on every change
    auto_save: bool = Field(
        default=False,
        description="Automatically save config to the latest file",
    )

    config_files: ConfigFiles = []
    """
    The config file paths that were read to create this config,
     sorted lowest -> highest priority, empty by default.
    Registers user intent, might contain non-existent paths.
    The actual sources are in `self._origin`.
    Usage:
    ```python
    from typing import Annotated
    from notifig import Config, ConfigFiles

    class AppConfig(Config):
        config_files: Annotated[
            ConfigFiles,
            # Add CLI shortcuts
            CLIFlags("c", "config"),
        ] = [
            "./.config.json",
            "./config.yaml",
        ]
    ```
    """

    # The parsed sources used to create this config
    _origin: ConfigOrigin = PrivateAttr(default_factory=ConfigOrigin)


    @override
    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)

        @self.on_change()
        def auto_save(
            section: ConfigSection, changes: tuple[ConfigChange, ...]
        ) -> None:
            """Saves the changed paths to the last config file read, if `auto_save` is on.

            The patch is the changed paths only, dumped through the model so each
            field keeps its own serialisation, so a value that came from the
            environment or the command line is never written: it never changed,
            so it is never in `changes`.
            """
            if not self.auto_save:
                return
            if not self.config_files:
                raise ValueError("Cannot auto-save since no config file was read.")

            created_or_updated = []
            removed = []
            for change in changes:
                if isinstance(change, Deleted):
                    removed.append(change.path)
                else:
                    created_or_updated.append(change.path)
            if not created_or_updated and not removed:
                return

            # Serialize the config with only the specified paths
            data = (
                self.model_dump(
                    mode="json",
                    include=nested_include(created_or_updated),
                )
                if created_or_updated
                else {}
            )
            save_config(
                data=data,
                path=self.config_files[-1],
                remove=removed or None,
                patch=True,
            )

    @override
    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """
        Build the stack of settings sources.

        The CLI source uses the default Pydantic-settings flow that reads
        `ConfigDict.cli_parse_args: bool` to decide whether to parse CLI args.

        The `.env` source by default will raise if an unrelated key is found.
        If `ConfigDict.dotenv_ignore_unrelated` is set to `True`, the source
        will be overridden to ignore them.

        File sources come from a custom `ConfigFileSource` that uses anyconfig.
        """

        # A key must match the flag name pydantic-settings generated for the field,
        #  which `cli_kebab_case` makes kebab-case: `max_context` -> `max-context`,
        #  a nested field -> `api.max-context`. Values are used verbatim, with no
        #  case conversion, and a one-character value gets a single dash. Expected:
        #  {"path.to.my-section": ["my-section", "m"]}
        #  Creates: `--my-section` and `-m`
        # Shortcuts from `model_config` (for inherited fields), then from each
        #  field's own `CliFlags`. A value may be one flag or a list of them.
        shortcuts: dict[str, list[str]] = {}
        for path, flags in (cls.model_config.get("cli_shortcuts") or {}).items():
            shortcuts[path.replace("_", "-")] = (
                [flags] if isinstance(flags, str) else list(flags)
            )
        for path, all_cli_flags in cls._cli_flags_from_schema().items():
            shortcuts.setdefault(path.replace("_", "-"), []).extend(
                flag for cli_flags in all_cli_flags for flag in cli_flags.flags
            )
        # A flag can only belong to one field, wherever it was declared
        claimed_by: dict[str, str] = {}
        for path, flags in shortcuts.items():
            for flag in flags:
                if flag in claimed_by:
                    raise ValueError(
                        f"Flag {flag!r} is claimed by both "
                        f"{claimed_by[flag]!r} and {path!r}"
                    )
                claimed_by[flag] = path

        if cls.model_config.get("dotenv_ignore_unrelated", False):
            # Ignore unrelated entries in .env
            dotenv_settings = DotEnvSourceIgnoringUnrelatedKeys(settings_cls)

        # Precedence high->low: init kwargs, CLI, env, then config files.
        return (
            init_settings,
            CliSettingsSource(
                settings_cls,
                cli_shortcuts=shortcuts,
            ),
            env_settings,
            dotenv_settings,
            ConfigFileSource(settings_cls),
        )

    def save(self, path: str | PathLike | None = None, *, full: bool = False) -> None:
        """
        Write this config to `path`, or to the last file it was read from.

        With `full=True` the entire config is , otherwise only the
        explicitly set entries are written.
        """
        target = path or (self.config_files[-1] if self.config_files else None)
        if target is None:
            raise ValueError(
                "Can't save config: no path was given and no config file was read"
            )
        save_config(self.model_dump(mode="json", exclude_unset=not full), target)
