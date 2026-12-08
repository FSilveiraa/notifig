"""Describes a Config's own config."""

from pydantic_settings import SettingsConfigDict


class ConfigDict(SettingsConfigDict, total=False):
    """
    Defines the settings for a notifig Config in the `model_config` field.

    Usage:
    ```python
    from notifig import Config, ConfigDict

    class AppConfig(Config):
        model_config = ConfigDict(
            # CLI flags exist with full path by default, and should be set
            #  with `Annotated[..., CLIFlags]`
            cli_shortcuts={
                "api.url": ["u", "url"],  # -u
                "log_file": "log"         # --log
            },
            merge_lists_in_files=True,
            merge_lists_in_files_unique=True,
        )
    ```

    Pydantic-settings merges these model fields with the base ones, so we inherit useful
     defaults like `cli_shortcuts`.
    Another one is `env_file`, which Config sets to `env_file=".env"`.
    Set `env_file=None` to disable reading local env files by default.

    NOTE: it would be great for this class to be able to hold defaults, it can't because
     SettingsConfigDict subclasses TypedDict. So all the notifig defaults for the below
     fields live in `Config.model_config: ConfigDict(...)`
    """

    # Whether a list named in several config files is appended to, or replaced by
    # the later file's value. Off by default.
    # NOTE: dicts always merge by key.
    # NOTE: only applies to merging multiple file sources, a CLI value will always override.
    merge_lists_in_files: bool

    # Whether a merged list from a file source should drop repeated entries (keeping the first
    #  occurrence). Only consulted when `merge_lists_in_files` is True.
    merge_lists_in_files_unique: bool

    # Whether to ignore all unrelated entries in a .env file, raises if False
    dotenv_ignore_unrelated: bool
