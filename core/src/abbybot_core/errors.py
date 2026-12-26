"""Domain errors raised by AbbyBot services.

Applications translate these into user-facing replies (the bot through i18n, the API as HTTP
errors). Services never build user-facing text for errors themselves.
"""


class AbbyBotError(Exception):
    """Base class for every expected, domain-level error."""


class GuildNotRegisteredError(AbbyBotError):
    def __init__(self, guild_id: int) -> None:
        super().__init__(f"Guild {guild_id} is not registered")
        self.guild_id = guild_id


class UserOptedOutError(AbbyBotError):
    """The user chose not to participate: nothing may be stored or done about them."""

    def __init__(self, user_id: int) -> None:
        super().__init__(f"User {user_id} does not participate")
        self.user_id = user_id


class ImageTooLargeError(AbbyBotError):
    def __init__(self, size: int, limit: int) -> None:
        super().__init__(f"Image of {size} bytes exceeds the {limit} bytes limit")
        self.size = size
        self.limit = limit


class UnsupportedImageError(AbbyBotError):
    """Not a PNG, JPEG, GIF or WebP file."""


class RateLimitedError(AbbyBotError):
    def __init__(self, retry_after: float) -> None:
        super().__init__(f"Rate limited, retry in {retry_after:.1f}s")
        self.retry_after = retry_after


class ExternalServiceError(AbbyBotError):
    """A third-party service did not give an answer."""

    def __init__(self, service: str) -> None:
        super().__init__(f"{service} did not give an answer")
        self.service = service


class ExternalUnavailableError(ExternalServiceError):
    """It is down, too slow or limiting us."""


class ExternalRejectedError(ExternalUnavailableError):
    """It does not accept what AbbyBot sends: a bad key or request, for the team to fix."""

    def __init__(self, service: str, status: int) -> None:
        super().__init__(service)
        self.status = status


class ExternalNotFoundError(ExternalServiceError):
    """It works, but does not have what was asked for."""
