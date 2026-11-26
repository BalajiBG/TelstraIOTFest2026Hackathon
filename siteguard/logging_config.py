import logging
import re

_SECRET_PATTERN = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+|(token|authorization|api[_-]?key)\s*[=:]\s*\S+")


class RedactingFilter(logging.Filter):
    """Removes anything resembling a credential from log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = _SECRET_PATTERN.sub("[REDACTED]", message)
        record.args = ()
        return True


def get_logger(name: str = "resilio") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        handler.addFilter(RedactingFilter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
