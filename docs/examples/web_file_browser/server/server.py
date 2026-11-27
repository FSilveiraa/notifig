from typing import Any, Callable, Awaitable
import functools
from functools import cached_property
from pathlib import Path

import uvicorn
from blacksheep import (
    Application,
    Cookie,
    Request,
    Response,
    html,
    json,
    redirect,
    status_code,
    text,
)
from blacksheep.exceptions import Unauthorized

from .config import ServerConfig
from ..filesystem import FilesystemBrowser
from ..user import AuthenticationManager, NoSuchUser, WrongPassword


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
        self._register_middleware()
        self._register_error_handlers()


    @functools.cache
    def template(self, file_name: str | None = None) -> str:
        file_name = file_name or "index.html"
        return (Path(__file__).parent / "../templates" / file_name).read_text()


    def _register_routes(self):
        @self.router.get("/")
        async def index() -> Response:
            """Main page."""
            return html(self.template("index.html"))


        @self.router.get("/login")
        async def login_page(request: Request) -> Response:
            """Login page."""
            return html(self.template("login.html"))


        @self.router.post("/login")
        async def login_submit(request: Request) -> Response:
            """Validates login credentials and records session cookie."""
            credentials = await request.json()
            token = self.authentication_manager.login(
                username=credentials["username"],
                password=credentials["password"],
            )
            # Get a response from an OK status code, populate with session cookie
            response = status_code(200)
            response.set_cookie(Cookie("session", token))
            return response


        @self.router.get("/files/{path:path}")
        async def list_path(path: str) -> Response:
            """Lists info for all entries under a path."""
            entries = self.filesystem_browser.list_directory(path)
            return json({
                entry.path.name: entry.model_dump(mode="json")
                for entry in entries
            })


        @self.router.get("/config/filesystem")
        async def get_filesystem_config() -> Response:
            """Returns config for filesystem browser."""
            return json(self.filesystem_browser.config.model_dump(mode="json"))


        @self.router.patch("/config/filesystem")
        async def update_filesystem_config(request: Request) -> Response:
            """Updates config for filesystem browser."""
            data = await request.json()
            await self.filesystem_browser.config.set_and_wait(**data)


    def _register_middleware(self):
        async def check_auth(
                request: Request,
                handler: Callable[[Request], Awaitable[Response]],
        ) -> Response:
            """Redirects to login for all non-logged requests."""
            if request.path != "/login" and self.authentication_manager.needs_login():
                session_token = request.cookies.get("session")
                if (
                        not session_token
                        or not self.authentication_manager.is_logged_in(session_token)
                ):
                    return redirect("/login")
            return await handler(request)

        self.middlewares.append(check_auth)


    def _register_error_handlers(self):
        # Return a 404 for a missing path or trying to list a file
        @self.exception_handler(NotADirectoryError)
        @self.exception_handler(FileNotFoundError)
        async def file_not_found(
            application: Application, request: Request, exception: FileNotFoundError
        ) -> Response:
            return text(str(exception), status=404)

        # Return a 403 for an unavailable path, wrong user or password
        @self.exception_handler(PermissionError)
        @self.exception_handler(NoSuchUser)
        @self.exception_handler(WrongPassword)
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
