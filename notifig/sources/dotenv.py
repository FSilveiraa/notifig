from __future__ import annotations

from typing import override

from pydantic_settings import DotEnvSettingsSource, EnvSettingsSource


class DotEnvSourceIgnoringUnrelatedKeys(DotEnvSettingsSource):
    """A `DotEnvSettingsSource` that ignores unrelated keys in `.env`."""

    @override
    def __call__(self):
        # HACK: `DotEnvSettingsSource.__call__` calls `EnvSettingsSource.__call__`
        # to collect declared fields and then appends every remaining key from the
        # `.env` file regardless of `extra`. Calling `EnvSettingsSource.__call__`
        # directly skips that second pass so `extra="forbid"` on `ConfigSection`
        # does not reject unrelated `.env` keys.
        return EnvSettingsSource.__call__(self)
