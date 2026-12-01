"""End-to-end: dictConfig -> StructuredQueueHandler -> QueueListener -> real handlers."""

import json
import logging
import logging.handlers

import pytest

from fellerbuncher.config import load_smtp_settings
from fellerbuncher.handlers import StructuredQueueHandler
from fellerbuncher.harvester import build_logging_config, setup_logging

SMTP_ENV = {
    "EMAIL_HOST": "smtp.example.com",
    "EMAIL_PORT": "587",
    "EMAIL_SENDER": "app@example.com",
    "EMAIL_TO": "a@x,b@y",
}


@pytest.fixture
def configured(tmp_path, monkeypatch, clean_root_logger):
    """Return a function that runs setup_logging() (no SMTP) in a temp dir.

    The test must call it from its own body: dictConfig binds
    ``ext://sys.stdout``/``sys.stderr`` when it runs, and pytest's capture
    streams from fixture setup are closed before the test body starts.
    """
    monkeypatch.chdir(tmp_path)
    shutdowns = []

    def run():
        shutdown = setup_logging(None)
        shutdowns.append(shutdown)
        return logging.getLogger("it"), shutdown

    yield run
    for shutdown in shutdowns:
        shutdown()


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_build_config_without_smtp_has_no_mail_handler():
    cfg = build_logging_config(None)
    assert "fellerbuncher_mail" not in cfg["handlers"]
    assert "fellerbuncher_mail" not in cfg["handlers"]["queue_handler"]["handlers"]


def test_build_config_with_smtp_adds_mail_handler():
    cfg = build_logging_config(
        load_smtp_settings({**SMTP_ENV, "EMAIL_USER": "u", "EMAIL_PWD": "p"})
    )
    mail = cfg["handlers"]["fellerbuncher_mail"]
    assert mail["mailhost"] == ("smtp.example.com", 587)
    assert mail["toaddrs"] == ["a@x", "b@y"]
    assert mail["credentials"] == ("u", "p")
    assert mail["secure"] == ()
    assert cfg["handlers"]["queue_handler"]["handlers"][-1] == "fellerbuncher_mail"


def test_build_config_without_credentials_skips_starttls():
    mail = build_logging_config(load_smtp_settings(SMTP_ENV))["handlers"]["fellerbuncher_mail"]
    assert mail["credentials"] is None
    assert mail["secure"] is None


def test_build_config_returns_fresh_dict():
    a = build_logging_config(load_smtp_settings(SMTP_ENV))
    b = build_logging_config(None)
    assert "fellerbuncher_mail" not in b["handlers"]["queue_handler"]["handlers"]
    assert a is not b


def test_root_uses_structured_queue_handler(configured):
    configured()
    # pytest's logging plugin may add its own capture handler to root; ignore it.
    ours = [h for h in logging.getLogger().handlers if isinstance(h, logging.handlers.QueueHandler)]
    assert len(ours) == 1
    assert isinstance(ours[0], StructuredQueueHandler)


def test_stdout_stderr_split_and_jsonl(configured, tmp_path, capsys):
    log, shutdown = configured()
    log.debug("d")
    log.info("i %s", "arg", extra={"job_id": 7})
    log.warning("w")
    log.error("e")
    log.critical("c")
    try:
        1 / 0
    except ZeroDivisionError:
        log.exception("boom")
    shutdown()

    out, err = capsys.readouterr()
    # stdout: INFO only (handler level INFO + NonErrorFilter); DEBUG is below handler level.
    assert out.splitlines()[-1].endswith(": i arg")
    assert len(out.splitlines()) == 1
    # stderr: WARNING and above, with traceback after the exception line.
    for word in ("[WARNING|", "[ERROR|", "[CRITICAL|", "boom\nTraceback", "ZeroDivisionError"):
        assert word in err
    assert "i arg" not in err

    rows = read_jsonl(tmp_path / "logs" / "fellerbuncher.log.jsonl")
    assert [r["level"] for r in rows] == ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL", "ERROR"]
    assert rows[1]["message"] == "i arg" and rows[1]["job_id"] == 7
    assert rows[-1]["message"] == "boom"
    assert "ZeroDivisionError" in rows[-1]["exc_info"]

    errors = read_jsonl(tmp_path / "logs" / "fellerbuncher_error.log.jsonl")
    assert [r["level"] for r in errors] == ["ERROR", "CRITICAL", "ERROR"]


def test_creates_logs_dir(configured, tmp_path):
    configured()
    assert (tmp_path / "logs").is_dir()


def test_shutdown_is_idempotent(configured):
    _, shutdown = configured()
    shutdown()
    shutdown()  # must not raise


def test_shutdown_after_direct_listener_stop(configured):
    _, shutdown = configured()
    logging.getHandlerByName("queue_handler").listener.stop()
    shutdown()  # used to raise AttributeError: 'NoneType' object has no attribute 'join'
