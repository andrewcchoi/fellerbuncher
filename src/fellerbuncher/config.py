"""Email (SMTP) settings for the error-mail log handler.

Nothing is read at import time. Call ``load_smtp_settings()`` after the
environment is populated (e.g. after ``dotenv.load_dotenv()``).

Environment variables:
  EMAIL_HOST     SMTP server hostname                      (required for email)
  EMAIL_PORT     SMTP server port, a single integer        (required for email)
  EMAIL_SENDER   From address                              (required for email)
  EMAIL_TO       Recipient(s), comma-separated             (required for email)
  EMAIL_USER     SMTP login user      (optional; must be set together with EMAIL_PWD)
  EMAIL_PWD      SMTP login password  (optional; must be set together with EMAIL_USER)
  EMAIL_TIMEOUT  SMTP timeout in seconds (optional, default 5)

If none of the required variables are set, email is disabled. If only some
are set, ``load_smtp_settings()`` raises ``ValueError`` naming what's missing.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass

REQUIRED_VARS = ("EMAIL_HOST", "EMAIL_PORT", "EMAIL_SENDER", "EMAIL_TO")
DEFAULT_TIMEOUT = 5.0


@dataclass(frozen=True)
class SMTPSettings:
  host: str
  port: int
  sender: str
  to: tuple[str, ...]
  user: str | None = None
  password: str | None = None
  timeout: float = DEFAULT_TIMEOUT

  @property
  def credentials(self) -> tuple[str, str] | None:
    if self.user is None or self.password is None:
      return None
    return (self.user, self.password)

  def __repr__(self) -> str:
    # Never leak the password into logs/tracebacks.
    pwd = "***" if self.password is not None else None
    return (
      f"SMTPSettings(host={self.host!r}, port={self.port!r}, sender={self.sender!r}, "
      f"to={self.to!r}, user={self.user!r}, password={pwd!r}, timeout={self.timeout!r})"
    )


def _get(env: Mapping[str, str], name: str) -> str | None:
  """Return the stripped value, treating unset and blank the same."""
  value = env.get(name)
  if value is None:
    return None
  value = value.strip()
  return value or None


def _parse_port(raw: str) -> int:
  if "," in raw:
    raise ValueError(
      f"EMAIL_PORT must be a single port number, got {raw!r}. "
      "(The old comma-separated format used the second value; set EMAIL_PORT to that port.)"
    )
  try:
    port = int(raw)
  except ValueError:
    raise ValueError(f"EMAIL_PORT must be an integer, got {raw!r}") from None
  if not 0 < port < 65536:
    raise ValueError(f"EMAIL_PORT must be between 1 and 65535, got {port}")
  return port


def _parse_timeout(raw: str | None) -> float:
  if raw is None:
    return DEFAULT_TIMEOUT
  try:
    timeout = float(raw)
  except ValueError:
    raise ValueError(f"EMAIL_TIMEOUT must be a number of seconds, got {raw!r}") from None
  if timeout <= 0:
    raise ValueError(f"EMAIL_TIMEOUT must be positive, got {timeout}")
  return timeout


def load_smtp_settings(env: Mapping[str, str] | None = None) -> SMTPSettings | None:
  """Build SMTP settings from the environment.

  Returns None when email is not configured at all. Raises ValueError when it
  is partially or invalidly configured.
  """
  env = os.environ if env is None else env

  values = {name: _get(env, name) for name in REQUIRED_VARS}
  user = _get(env, "EMAIL_USER")
  # Passwords are taken verbatim (no strip) but blank still means unset.
  password = env.get("EMAIL_PWD") or None

  if all(v is None for v in values.values()):
    if user is not None or password is not None:
      raise ValueError(
        "EMAIL_USER/EMAIL_PWD are set but email is not configured; "
        f"also set: {', '.join(REQUIRED_VARS)}"
      )
    return None

  missing = [name for name, v in values.items() if v is None]
  if missing:
    raise ValueError(f"Email logging is partially configured; missing: {', '.join(missing)}")

  if (user is None) != (password is None):
    raise ValueError("EMAIL_USER and EMAIL_PWD must be set together (or both left unset)")

  recipients = tuple(addr.strip() for addr in values["EMAIL_TO"].split(",") if addr.strip())
  if not recipients:
    raise ValueError(f"EMAIL_TO has no addresses: {values['EMAIL_TO']!r}")

  return SMTPSettings(
    host=values["EMAIL_HOST"],
    port=_parse_port(values["EMAIL_PORT"]),
    sender=values["EMAIL_SENDER"],
    to=recipients,
    user=user,
    password=password,
    timeout=_parse_timeout(_get(env, "EMAIL_TIMEOUT")),
  )
