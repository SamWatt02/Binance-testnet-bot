"""
bot/logging_config.py

Central logging configuration for the trading bot.

Sets up a single "trading_bot" logger that writes:
- Detailed (DEBUG+) structured entries to a rotating log file, so every
  API request, response, and error is auditable after the fact.
- Warnings/errors only to the console, so interactive use stays clean
  (the CLI layer prints its own user-facing summaries separately).
"""

import logging
import os
from logging.handlers import RotatingFileHandler

# trading_bot/logs/trading_bot.log, regardless of current working directory
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")

_configured = False


def setup_logging(level: int = logging.DEBUG) -> logging.Logger:
    """
    Idempotent: safe to call multiple times (e.g. from cli.py and from
    tests) without duplicating handlers.
    """
    global _configured
    logger = logging.getLogger("trading_bot")

    if _configured:
        return logger

    os.makedirs(LOG_DIR, exist_ok=True)
    logger.setLevel(level)

    file_format = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_format = logging.Formatter(fmt="%(levelname)-8s | %(message)s")

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_format)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(console_format)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False  # don't double-log via the root logger

    _configured = True
    logger.debug("Logging initialized. Detailed logs are written to %s", LOG_FILE)
    return logger
