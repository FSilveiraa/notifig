"""Annotation for a list of absolute paths for config files"""

from typing import Annotated
from pydantic import Field

from .annotation import AbsolutePath


ConfigFiles = Annotated[
    list[AbsolutePath],
    Field(
        # Do not export when serializing the model instance
        exclude=True,
        # Validate default values
        validate_default=True,
    )
]
