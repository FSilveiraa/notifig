from .config import UsersConfig, UserAuth


class NoSuchUser(ValueError):
    def __init__(self, username: str):
        super().__init__(f"Unknown username '{username}'.")


class WrongPassword(ValueError):
    def __init__(self, username: str):
        super().__init__(f"Wrong password for username '{username}'.")



class AuthenticationManager:
    def __init__(self, config: UsersConfig):
        self.config = config


    def check(self, credentials: dict[str, Any]) -> UserAuth:
        username = credentials['username']
        try:
            user = self.config[username]
        except KeyError:
            raise NoSuchUser(username)
        else:
            if user.password != credentials['password']:
                raise WrongPassword(username)
        return user

    def needs_login(self) -> bool:
        """Login is required if any users are configured."""
        return len(self.config)
