# Fellerbuncher

A ready-made Python logging setup built on the standard library's `logging.config.dictConfig`. Records go through a queue to a background thread, which sends them to:

| Handler | Level | Output |
|---|---|---|
| `stdout` | DEBUG–INFO (INFO and below) | one-line text: `timestamp: message` |
| `stderr` | WARNING and above | detailed text: `timestamp [LEVEL\|module\|Lline]: message` + traceback |
| `fellerbuncher_json` | DEBUG and above | `logs/fellerbuncher.log.jsonl` (JSON Lines, rotating) |
| `fellerbuncher_json_error` | ERROR and above | `logs/fellerbuncher_error.log.jsonl` (JSON Lines, rotating) |
| `fellerbuncher_mail` | ERROR and above | email via SMTP, **only if configured** |

Log files rotate at 400 KB and keep 3 backups.

```
logger ──▶ StructuredQueueHandler ──▶ queue ──▶ QueueListener thread ──┬─▶ stdout
                                                                        ├─▶ stderr
                                                                        ├─▶ fellerbuncher.log.jsonl
                                                                        ├─▶ fellerbuncher_error.log.jsonl
                                                                        └─▶ SMTP (optional)
```

Because the slow handlers (file, SMTP) run on the listener thread, the code doing the logging never waits on them.

## Requirements

- **Python 3.12+.** The code uses `typing.override` and dictConfig's `QueueHandler` `handlers:` key, both added in 3.12. `pyproject.toml` enforces this, so installing on an older Python is refused.
- `python-dotenv` (installed automatically)

## Installing in your project

Not on PyPI; install from GitHub:

```bash
uv add "git+https://github.com/andrewcchoi/fellerbuncher@main"
# or
pip install "git+https://github.com/andrewcchoi/fellerbuncher@main"
```

Pin a tag or commit instead of `@main` for reproducible builds.

## Developing

With [uv](https://docs.astral.sh/uv/):

```bash
uv sync                   # creates .venv, installs the project + dev group from uv.lock
cp .env.example .env      # optional: only needed for error emails
```

Or with pip:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"   # or `pip install -e .` without pytest
cp .env.example .env      # optional: only needed for error emails
```

## Tests

```bash
uv run pytest             # or `pytest` inside an activated venv
```

The tests cover config parsing, the JSON formatter and filter, the queue handler, and an end-to-end run through `setup_logging()` into a temp directory. CI runs them on Python 3.12–3.14 (`.github/workflows/tests.yml`).

## Configuration

Email is the only thing that needs configuring, and it's optional. Settings come from environment variables, or from a `.env` file loaded by `python-dotenv`. See [`.env.example`](.env.example).

| Variable | Required for email | Notes |
|---|---|---|
| `EMAIL_HOST` | yes | SMTP server hostname |
| `EMAIL_PORT` | yes | a **single** port number, e.g. `587` |
| `EMAIL_SENDER` | yes | From address |
| `EMAIL_TO` | yes | one or more recipients, comma-separated |
| `EMAIL_USER` | no | SMTP login; must be set together with `EMAIL_PWD`. When set, STARTTLS is used |
| `EMAIL_PWD` | no | SMTP password; must be set together with `EMAIL_USER` |
| `EMAIL_TIMEOUT` | no | SMTP timeout in seconds (default `5`) |

- **None of the required variables set:** email is disabled and everything else works.
- **Only some set:** startup stops with `Configuration error: …` naming what's missing.

## Running the demo

Logs go to `logs/` under the current directory:

```bash
uv run python -m fellerbuncher   # or `python -m fellerbuncher` in an activated venv
```

It logs one message at every level, one exception and one stack trace. `logs/` is created if it doesn't exist.

## Using it in your own code

```python
import logging

from dotenv import load_dotenv

from fellerbuncher import load_smtp_settings, setup_logging

load_dotenv()
setup_logging(load_smtp_settings())   # pass None (or nothing) to skip email

log = logging.getLogger(__name__)
log.info("job started", extra={"job_id": 42})   # extra fields become JSON keys
```

Call `setup_logging()` once, at startup. It stops the listener automatically at exit (`atexit`). It also returns a `shutdown()` function you can call to flush and stop logging earlier. Calling it more than once is safe.

Do this once in your entry point. Other modules just use `logging.getLogger(__name__)`; they don't import fellerbuncher.

## Output

Console:

```text
2026-11-30T19:25:59-0800: Fellerbuncher started
2026-11-30T19:25:59-0800 [ERROR|__main__|L30]: exception message
Traceback (most recent call last):
  ...
ZeroDivisionError: division by zero
```

JSON Lines (one object per line, pretty-printed here):

```json
{
  "timestamp": "2026-12-01T03:25:59.359509+00:00",
  "level": "ERROR",
  "thread_name": "MainThread",
  "task_name": null,
  "logger": "__main__",
  "module": "__main__",
  "function": "main",
  "line": 30,
  "message": "exception message",
  "exc_info": "Traceback (most recent call last):\n  File \".../fellerbuncher/__main__.py\", line 28, in main\n    1 / 0\n    ~~^~~\nZeroDivisionError: division by zero"
}
```

- `exc_info` and `stack_info` are separate fields, so `message` is always just the message.
- Keys passed with `extra={...}` are added as top-level fields.
- An `extra` key that clashes with a built-in field (e.g. `level`) is written as `extra_level`.

## Project layout

| File | Purpose |
|---|---|
| `src/fellerbuncher/__init__.py` | public API: `setup_logging`, `build_logging_config`, `load_smtp_settings`, `SMTPSettings`, `StructuredQueueHandler`, `HarvestJSONFormatter`, `NonErrorFilter` |
| `src/fellerbuncher/harvester.py` | `build_logging_config()` (the dictConfig dict) and `setup_logging()` |
| `src/fellerbuncher/__main__.py` | the demo (`python -m fellerbuncher`) |
| `src/fellerbuncher/handlers.py` | `StructuredQueueHandler`: a `QueueHandler` that keeps the message and traceback separate (the stdlib version merges them on 3.12+) |
| `src/fellerbuncher/formatter.py` | `HarvestJSONFormatter` (JSON Lines output) and `NonErrorFilter` (keeps stdout to INFO and below) |
| `src/fellerbuncher/config.py` | `load_smtp_settings()`: reads and checks the `EMAIL_*` variables |
| `tests/` | pytest suite |
| `pyproject.toml` | package metadata, dependencies, Python 3.12+ requirement, pytest settings |
| `harvesting_configs/examples/` | step-by-step reference configs from the mCoding video. These are **for reading, not loading**: their `mylogger.*` paths refer to the video's code, not this repo |

## Credits

Based on mCoding's [Modern Python Logging](https://youtu.be/9L77QExPmI0) ([source](https://github.com/mCodingLLC/VideosSampleCode/tree/master/videos/135_modern_logging)).

## License

[MIT](LICENSE)
