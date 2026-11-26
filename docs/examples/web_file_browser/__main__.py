import asyncio

from .config import WebFileBrowserConfig
from .filesystem import FilesystemBrowser
from .server import FileBrowserServer
from .user import AuthenticationManager


def run():
    config = WebFileBrowserConfig()
    file_browser = FilesystemBrowser(config.filesystem)
    authentication_manager = AuthenticationManager(config.users)
    server = FileBrowserServer(
        config=config.server,
        filesystem_browser=file_browser,
        authentication_manager=authentication_manager,
    )
    server.run()


run()
