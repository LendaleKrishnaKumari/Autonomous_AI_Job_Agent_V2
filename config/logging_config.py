
import json
import logging
from logging.handlers import RotatingFileHandler

from config import settings


class JsonFormatter(logging.Formatter):
    """Format log records as structured JSON."""

    def format(self, record):
        entry = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(entry, ensure_ascii=False)


def setup_logging():
    """Configure console and rotating file logging."""

    settings.LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    # Avoid duplicate handlers if setup_logging is called again.
    if getattr(root, "_agent_logging_configured", False):
        return

    file_handler = RotatingFileHandler(
        settings.LOG_FILE,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(JsonFormatter())

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
    )

    root.addHandler(file_handler)
    root.addHandler(console_handler)
    root._agent_logging_configured = True
