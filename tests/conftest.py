import logging
import sys

import pytest


def make_record(
    msg="hello",
    args=(),
    level=logging.INFO,
    exc_info=None,
    name="test",
    **extra,
) -> logging.LogRecord:
    record = logging.LogRecord(name, level, __file__, 10, msg, args, exc_info, func="fn")
    record.__dict__.update(extra)
    return record


def raised(exc: BaseException):
    """Return a real exc_info tuple (with traceback) for ``exc``."""
    try:
        raise exc
    except BaseException:
        return sys.exc_info()


@pytest.fixture
def clean_root_logger():
    """Snapshot and restore root logger handlers/level around a test."""
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    yield root
    for h in root.handlers[:]:
        root.removeHandler(h)
        h.close()
    for h in saved_handlers:
        root.addHandler(h)
    root.setLevel(saved_level)
