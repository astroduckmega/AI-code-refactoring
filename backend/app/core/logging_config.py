"""
Centralized logging configuration. Every module gets a logger via
`logging.getLogger(__name__)`; this just configures the root handlers once,
on app startup, with a consistent format and both console + file output.
"""
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path("./logs")
LOG_DIR.mkdir(exist_ok=True)


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if root.handlers:  # avoid duplicate handlers on reload
        return

    root.setLevel(level)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s", "%Y-%m-%d %H:%M:%S"
    )

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)
    root.addHandler(console)

    # Do not write inside the watched tree during `uvicorn --reload`.
    if os.getenv("ENVIRONMENT", "development").lower() != "development":
        file_handler = RotatingFileHandler(
            LOG_DIR / "app.log", maxBytes=5_000_000, backupCount=3
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)

    # Quiet down noisy third-party libraries
    logging.getLogger("transformers").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
