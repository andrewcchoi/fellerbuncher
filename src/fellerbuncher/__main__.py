"""Demo: ``python -m fellerbuncher`` logs one message at every level."""

import logging

from dotenv import load_dotenv

from fellerbuncher import load_smtp_settings, setup_logging


def main() -> None:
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


if __name__ == "__main__":
  main()
