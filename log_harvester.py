import atexit
import logging.config
import logging.handlers
import pathlib
from collections.abc import Callable

from _config import SMTPSettings, load_smtp_settings


def build_logging_config(smtp: SMTPSettings | None = None) -> dict:
  """Return the dictConfig for the Fellerbuncher application.

  The error-mail handler is only included when ``smtp`` is given.
  """

  harvestConfig = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
      "simple": {
        "format": "%(asctime)s: %(message)s",
        "datefmt": "%Y-%m-%dT%H:%M:%S%z"
      },
      "detailed": {
        "format": "%(asctime)s [%(levelname)s|%(module)s|L%(lineno)d]: %(message)s",
        "datefmt": "%Y-%m-%dT%H:%M:%S%z"
      },
      "json": {
        "()": "log_formatter.HarvestJSONFormatter",
        "fmt_keys": {
          "timestamp": "timestamp",
          "level": "levelname",
          "thread_name": "threadName",
          "task_name": "taskName",
          "logger": "name",
          "module": "module",
          "function": "funcName",
          "line": "lineno",
          "message": "message"
        }
      }
    },
    "filters": {
      "no_errors": {
        "()": "log_formatter.NonErrorFilter"
      }
    },
    "handlers": {
      "stdout": {
        "class": "logging.StreamHandler",
        "level": "INFO",
        "formatter": "simple",
        "stream": "ext://sys.stdout",
        "filters": ["no_errors"]
      },
      "stderr": {
        "class": "logging.StreamHandler",
        "level": "WARNING",
        "formatter": "detailed",
        "stream": "ext://sys.stderr"
      },
      "fellerbuncher_json": {
        "class": "logging.handlers.RotatingFileHandler",
        "level": "DEBUG",
        "formatter": "json",
        "filename": "logs/fellerbuncher.log.jsonl",
        "maxBytes": 400000,
        "backupCount": 3
      },
      "fellerbuncher_json_error": {
        "class": "logging.handlers.RotatingFileHandler",
        "level": "ERROR",
        "formatter": "json",
        "filename": "logs/fellerbuncher_error.log.jsonl",
        "maxBytes": 400000,
        "backupCount": 3
      },
      "queue_handler": {
        "class": "log_handlers.StructuredQueueHandler",
        "handlers": [
          "stdout",
          "stderr",
          "fellerbuncher_json",
          "fellerbuncher_json_error",
        ],
        "respect_handler_level": True
      }
    },
    "loggers": {
      "root": {
        "level": "DEBUG",
        "handlers": [
          "queue_handler"
        ]
      }
    }
  }

  if smtp is not None:
    harvestConfig["handlers"]["fellerbuncher_mail"] = {
      "class": "logging.handlers.SMTPHandler",
      "level": "ERROR",
      "formatter": "json",
      "mailhost": (smtp.host, smtp.port),
      "fromaddr": smtp.sender,
      "toaddrs": list(smtp.to),
      "subject": "Fellerbuncher Error",
      "credentials": smtp.credentials,
      # SMTPHandler only uses `secure` (STARTTLS) when credentials are set.
      "secure": () if smtp.credentials else None,
      "timeout": smtp.timeout,
    }
    harvestConfig["handlers"]["queue_handler"]["handlers"].append("fellerbuncher_mail")

  return harvestConfig


def setup_logging(smtp: SMTPSettings | None = None) -> Callable[[], None]:
  """Configure logging for the Fellerbuncher application and start the queue listener.

  Returns a ``shutdown()`` function that stops the listener and flushes queued
  records. It is also registered with ``atexit``. Calling it more than once is
  safe, and so is calling it after the listener was stopped directly.
  """

  harvestConfig = build_logging_config(smtp)

  # Create logs directory if it doesn't exist
  logs_dir = pathlib.Path("logs")
  logs_dir.mkdir(parents=True, exist_ok=True)

  logging.config.dictConfig(harvestConfig)
  queue_handler = logging.getHandlerByName("queue_handler")
  listener = getattr(queue_handler, "listener", None)
  if listener is None:
    return lambda: None

  listener.start()

  def shutdown() -> None:
    # QueueListener.stop() is not idempotent on 3.12 (it calls _thread.join()
    # after _thread was set to None), so skip it if it's already stopped.
    if listener._thread is not None:
      listener.stop()

  atexit.register(shutdown)
  return shutdown


if __name__ == "__main__":
  from dotenv import load_dotenv

  load_dotenv()
  lumberjack = logging.getLogger(__name__)

  try:
    smtp_settings = load_smtp_settings()
  except ValueError as e:
    raise SystemExit(f"Configuration error: {e}") from None

  setup_logging(smtp_settings)

  lumberjack.info("Fellerbuncher started", extra={"acdc": "EXTRA INFO"})
  lumberjack.debug("Debugging information", extra={"acdc": "EXTRA DEBUG"})
  lumberjack.warning("Warning message", extra={"acdc": "EXTRA WARNING"})
  lumberjack.error("Error message", extra={"acdc": "EXTRA ERROR"})
  lumberjack.critical("Critical error message", extra={"acdc": "EXTRA CRITICAL"})

  try:
      1 / 0
  except ZeroDivisionError:
      lumberjack.exception("exception message")

  lumberjack.info("Stack info example", stack_info=True)