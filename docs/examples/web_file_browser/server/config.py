from typing import Annotated

from notifig import ConfigSection
from pydantic import BeforeValidator, Field, IPvAnyAddress


# An IP address that can read aliases like "localhost"
IPAddress = Annotated[
    IPvAnyAddress,
    BeforeValidator(lambda host: "127.0.0.1" if host == "localhost" else host),
]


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
