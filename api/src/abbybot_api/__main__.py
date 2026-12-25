"""Entry point: ``python -m abbybot_api`` or ``abbybot-api``."""

import uvicorn

from abbybot_api.app import create_app
from abbybot_api.config import get_api_settings
from abbybot_core.log import configure_logging


def main() -> None:
    settings = get_api_settings()
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings), host=settings.api_host, port=settings.api_port, log_config=None
    )


if __name__ == "__main__":
    main()
