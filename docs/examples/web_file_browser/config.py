from typing import Annotated

from pathlib import Path
from notifig import Config, ConfigSection, DynamicSection, AbsolutePath, PathPattern
from pydantic import BeforeValidator, Field, IPvAnyAddress, SecretStr


# An IP address that can read aliases like "localhost"
IPAddress = Annotated[
    IPvAnyAddress,
    BeforeValidator(lambda host: "127.0.0.1" if host == "localhost" else host),
]


class WebFileBrowserConfig(Config):
    class UserAuth(ConfigSection):
        """User credentials for a single user."""
        password: SecretStr = Field(description="Login password")

    class UsersConfig(DynamicSection[UserAuth]):
        """Known users identities."""

    users: UsersConfig = Field(
        description="Registered users. If empty, login is disabled.",
        default_factory=UsersConfig,
    )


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

    filesystem: FilesystemConfig = Field(
        description="How to read the filesystem",
        default_factory=FilesystemConfig,
    )


    class ServerConfig(ConfigSection):
        host: IPAddress = Field(
            description="The address to bind to.",
            default="localhost",
            # Convert the default "localhost" into a typed value
            validate_default=True,
        )
        port: int = Field(
            description="The port to listen on.",
            default=8080,
            # asserts 0 <= port <= 65535
            ge=0,
            le=65535,
        )

    server: ServerConfig = Field(
        description="Application server",
        default_factory=ServerConfig,
    )
