from pathlib import Path

from notifig import AbsolutePath, ConfigSection, PathPattern
from pydantic import Field


class FilesystemConfig(ConfigSection):
    root: AbsolutePath = Field(
        description="Where to start listing the filesystem.",
        default=Path.home(),
        frozen=True,  # The filesystem root is immutable
    )

    ignore: list[PathPattern] = Field(
        description="Path patterns to avoid listing.",
        # By default show all files and directories
        default_factory=list,
    )

    show_hidden: bool = Field(
        description="Show hidden files.",
        default=False,
    )
