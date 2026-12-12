import secrets

from .config import WebFileBrowserConfig


class NoSuchUser(ValueError):
    def __init__(self, username: str):
        super().__init__(f"Unknown username '{username}'.")


class WrongPassword(ValueError):
    def __init__(self, username: str):
        super().__init__(f"Wrong password for username '{username}'.")


class AuthenticationManager:
    def __init__(self, config: WebFileBrowserConfig.UsersConfig):
        self.config = config
        self._sessions: dict[str, tuple[WebFileBrowserConfig.UserAuth, str]] = {}


    def login(self, username: str, password: str) -> str:
        """Confirms credentials and returns session token."""
        user = self._check_credentials(username, password)
        token = secrets.token_urlsafe(32)
        self._sessions[token] = (user, token)
        return token


    def _check_credentials(self, username: str, password: str) -> WebFileBrowserConfig.UserAuth:
        """
        Returns UserAuth for passed credentials if it belongs to a registered user.
        Otherwise raises appropriate exception.
        """
        try:
            user = self.config[username]
        except KeyError:
            raise NoSuchUser(username) from None
        else:
            if user.password.get_secret_value() != password:
                raise WrongPassword(username)
        return user


    def needs_login(self) -> bool:
        """Login is required if any users are configured."""
        return len(self.config) > 0


    def is_logged_in(self, token: str) -> bool:
        """Is this user token mapped to a login session?"""
        return token in self._sessions
