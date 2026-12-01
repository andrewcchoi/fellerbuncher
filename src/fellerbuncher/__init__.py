"""Ready-made Python logging setup: queued handlers, console split, rotating
JSON Lines files, optional SMTP alerts.

Typical use::

    from fellerbuncher import load_smtp_settings, setup_logging

    setup_logging(load_smtp_settings())
"""

from fellerbuncher.config import SMTPSettings, load_smtp_settings
from fellerbuncher.formatter import HarvestJSONFormatter, NonErrorFilter
from fellerbuncher.handlers import StructuredQueueHandler
from fellerbuncher.harvester import build_logging_config, setup_logging

__all__ = [
  "HarvestJSONFormatter",
  "NonErrorFilter",
  "SMTPSettings",
  "StructuredQueueHandler",
  "build_logging_config",
  "load_smtp_settings",
  "setup_logging",
]
