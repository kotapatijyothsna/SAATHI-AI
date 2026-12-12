"""Structured logging configuration with secret redaction."""

import logging
import re

SECRET_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.]+", re.IGNORECASE),
    re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"),
    re.compile(r"(re_[0-9A-Za-z_]{16,})"),
    re.compile(r"(://[^:\s/]+:)[^@\s]+(@)"),
]


def _redact_text(text: str) -> str:
    msg = text
    for pat in SECRET_PATTERNS:
        if pat.groups >= 2:
            msg = pat.sub(r"\1[REDACTED]\2", msg)
        else:
            msg = pat.sub("[REDACTED]", msg)
    return msg


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _redact_text(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(_redact_text(a) if isinstance(a, str) else a for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: (_redact_text(v) if isinstance(v, str) else v) for k, v in record.args.items()}
        return True


def configure_logging(environment: str = "development") -> None:
    level = logging.INFO if environment.lower() == "production" else logging.INFO
    redactor = SecretRedactingFilter()

    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        root.addHandler(handler)
    for h in root.handlers:
        h.addFilter(redactor)
    root.setLevel(level)
