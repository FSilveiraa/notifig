import functools
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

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

from .filesystem import FilesystemBrowser
from .auth import AuthenticationManager, NoSuchUser, WrongPassword
from .config import WebFileBrowserConfig


TEMPLATES_DIR = Path(__file__).parent / "templates"


@functools.cache
def read_template(file_name: str) -> str:
    """Reads template contents. Each file is cached for the process."""
    return (TEMPLATES_DIR / file_name).read_text()


class FileBrowserServer(Application):
    def __init__(
            self,
            config: WebFileBrowserConfig.ServerConfig,
            filesystem_browser: FilesystemBrowser,
            authentication_manager: AuthenticationManager,
            **kwargs: Any
    ):
        super().__init__(**kwargs)
        self.config = config
        self.filesystem_browser = filesystem_browser
        self.authentication_manager = authentication_manager
        # Internal flag to restarting the server after a config change
        self._should_restart = False
        self._uvicorn: uvicorn.Server | None = None

        self._register_routes()
        self._register_middleware()
        self._register_error_handlers()
        self._register_config_observers()


    def _register_routes(self) -> None:
        @self.router.get("/")
        async def index() -> Response:
            """Main page."""
            return html(read_template("index.html"))


        @self.router.get("/login")
        async def login_page(request: Request) -> Response:
            """Login page."""
            return html(read_template("login.html"))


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


    def _register_middleware(self) -> None:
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


    def _register_error_handlers(self) -> None:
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


    def _new_uvicorn_server(self) -> uvicorn.Server:
        return uvicorn.Server(
            uvicorn.Config(
                app=self,
                host=str(self.config.host),
                port=self.config.port,
            ),
        )


    def _register_config_observers(self) -> None:
        @self.config.on_change("host", "port")
        def restart_server(section, changes) -> None:
            """Restart the server if the host or port changed."""
            self._should_restart = True
            self.stop()


    @property
    def real_port(self) -> int | None:
        """Returns the real bound port when the config sets `port=0`."""
        return (
            self._uvicorn.servers[0].sockets[0].getsockname()[1]
            if self._uvicorn is not None else None
        )


    async def run(self) -> None:
        while True:
            self._should_restart = False
            self._uvicorn = self._new_uvicorn_server()
            await self._uvicorn.serve()
            # When the server stops, confirm if we're expected to restart
            if not self._should_restart:
                break


    def stop(self) -> None:
        if self._uvicorn:
            # this is how uvicorn itself recommends stopping the server
            self._uvicorn.should_exit = True


    @property
    def is_running(self) -> bool:
        return self._uvicorn is not None and self._uvicorn.started

