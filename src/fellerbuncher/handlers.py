import copy
import logging
import logging.handlers
from typing import override


def has_exception(record: logging.LogRecord) -> bool:
    """True if the record carries a real exception.

    ``logger.error(..., exc_info=True)`` outside an ``except`` block yields
    ``(None, None, None)``, which the stdlib would render as "NoneType: None".
    """
    return bool(record.exc_info) and record.exc_info[0] is not None


class StructuredQueueHandler(logging.handlers.QueueHandler):
    """QueueHandler that keeps the message and traceback separate.

    The stdlib ``QueueHandler.prepare()`` (3.12+) formats the record, puts the
    traceback text into ``msg``/``message``, and sets ``exc_info``,
    ``exc_text`` and ``stack_info`` to None. Downstream formatters then can't
    tell the message from the traceback, so JSON output loses its ``exc_info``
    field.

    This version merges only ``msg % args`` into the message. It turns
    ``exc_info`` into text in ``exc_text`` and keeps ``stack_info`` (already a
    string). Text formatters still append both, because ``logging.Formatter``
    adds ``exc_text`` and ``stack_info`` to the output. JSON formatters can put
    them in separate fields.

    The traceback object itself is still dropped: it holds live frames and
    can't be pickled, so it shouldn't cross the queue.
    """

    _exc_formatter = logging.Formatter()

    @override
    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        # Copy so other handlers attached to the same logger see the original (bpo-35726).
        record = copy.copy(record)
        message = record.getMessage()
        record.message = message
        record.msg = message
        record.args = None

        if has_exception(record) and not record.exc_text:
            record.exc_text = self._exc_formatter.formatException(record.exc_info)
        record.exc_info = None
        return record
