"""
Centralised logging configuration for CampusOS.
Import and use get_logger() in any module.
"""
import logging
import sys
from datetime import datetime
from pathlib import Path


# Log directory
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)


def get_logger(name: str) -> logging.Logger:
    """
    Get a named logger with console + file output.

    Usage:
        from app.utils.logger import get_logger
        logger = get_logger("event_operations")
        logger.info("Student registered for event")
        logger.error("Database write failed", exc_info=True)
    """
    logger = logging.getLogger(f"campusos.{name}")

    if logger.handlers:
        return logger  # Already configured

    logger.setLevel(logging.DEBUG)

    # ── Console Handler ────────────────────────────────────────────
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(ColourFormatter())
    logger.addHandler(console)

    # ── File Handler ───────────────────────────────────────────────
    today = datetime.now().strftime("%Y-%m-%d")
    file_handler = logging.FileHandler(LOG_DIR / f"campusos_{today}.log", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))
    logger.addHandler(file_handler)

    logger.propagate = False
    return logger


class ColourFormatter(logging.Formatter):
    """Coloured console output."""

    COLOURS = {
        logging.DEBUG:    "\033[37m",   # grey
        logging.INFO:     "\033[36m",   # cyan
        logging.WARNING:  "\033[33m",   # yellow
        logging.ERROR:    "\033[31m",   # red
        logging.CRITICAL: "\033[35m",   # magenta
    }
    RESET = "\033[0m"

    def format(self, record):
        colour = self.COLOURS.get(record.levelno, "")
        record.levelname = f"{colour}{record.levelname:<8}{self.RESET}"
        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%H:%M:%S"
        )
        return fmt.format(record)


# Module-level convenience loggers
agent_logger  = get_logger("agents")
api_logger    = get_logger("api")
db_logger     = get_logger("database")
llm_logger    = get_logger("llm")
