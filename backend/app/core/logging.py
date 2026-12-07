"""Structured-ish logging with request IDs. Never log passwords, tokens or profile data."""
import logging

from app.core.errors import request_id_var


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(
        '{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","request_id":"%(request_id)s",'
        '"message":"%(message)s"}'))
    handler.addFilter(RequestIdFilter())
    root = logging.getLogger("yojana")
    root.handlers = [handler]
    root.setLevel(level)
    root.propagate = False
