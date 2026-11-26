import functools
from functools import cached_property
from typing import Any
from pathlib import Path

import uvicorn
from blacksheep import Application, Request, Response, redirect, text, html

from .config import ServerConfig
from ..filesystem import FilesystemBrowser
from ..user import AuthenticationManager


class FileBrowserServer(Application):
    def __init__(
            self,
            config: ServerConfig,
            filesystem_browser: FilesystemBrowser,
            authentication_manager: AuthenticationManager,
            **kwargs: Any
    ):
        super().__init__(**kwargs)
        self.config = config
        self.filesystem_browser = filesystem_browser
        self.authentication_manager = authentication_manager
        self._register_routes()
        self._register_error_handlers()


    @functools.cache
    def template(self, file_name: str | None = None) -> str:
        file_name = file_name or "index.html"
        return (Path(__file__).parent / file_name).read_text()


    def _register_routes(self):
        # Index
        @self.router.get("/")
        async def list_root() -> Response:
            """Redirects to login if needed, otherwise serves page template."""
            if self.authentication_manager.needs_login():
                return redirect("/login")
            else:
                return html(self.template("index.html"))


        @self.router.get("/login")
        async def login_page(request: Request) -> Response:
            """Serves login page."""


        @self.router.post("/login")
        async def login_submit(request: Request) -> Response:
            """Validates login credentials, if successful redirects to """


        @self.router.get("/files/{path:path}")
        async def list_path(path: str) -> Response:
            """Lists info for all entries under a path."""
            entries = self.filesystem_browser.list_directory(path)
            return json({
                entry.path.name: entry.model_dump(mode="json")
                for entry in entries
            })

        # Config get
        @self.router.get("/config/filesystem")
        async def get_filesystem_config() -> Response:
            return json(self.filesystem_browser.config.model_dump(mode="json"))

        # Config update
        @self.router.patch("/config/filesystem")
        async def update_filesystem_config(request: Request) -> Response:
            data = await request.json()
            await self.filesystem_browser.config.set_and_wait(**data)


    def _register_error_handlers(self):
        # Return a 404 for a missing path
        @self.exception_handler(NotADirectoryError)
        @self.exception_handler(FileNotFoundError)
        async def file_not_found(
            application: Application, request: Request, exception: FileNotFoundError
        ) -> Response:
            return text(str(exception), status=404)

        # Return a 403 for an unavailable path
        @self.exception_handler(PermissionError)
        async def permission_error(
            application: Application, request: Request, exception: PermissionError
        ) -> Response:
            return text(str(exception), status=403)


    def run(self) -> None:
        uvicorn.run(
            self,
            host=str(self.config.listen),
            port=self.config.port,
        )
