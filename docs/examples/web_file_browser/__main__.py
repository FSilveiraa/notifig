import asyncio

from .config import WebFileBrowserConfig
from .filesystem import FilesystemBrowser
from .server import FileBrowserServer
from .user import AuthenticationManager


def build_server(config: WebFileBrowserConfig) -> FileBrowserServer:
    file_browser = FilesystemBrowser(config.filesystem)
    authentication_manager = AuthenticationManager(config.users)
    server = FileBrowserServer(
        config=config.server,
        filesystem_browser=file_browser,
        authentication_manager=authentication_manager,
    )
    return server


def run() -> None:
    server = build_server(WebFileBrowserConfig())
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        # Ctrl+C gets re-raised by uvicorn
        pass


if __name__ == "__main__":
    run()
