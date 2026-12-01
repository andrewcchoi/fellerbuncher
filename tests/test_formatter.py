import json
import logging

import pytest
from conftest import make_record, raised

from fellerbuncher.formatter import HarvestJSONFormatter, NonErrorFilter

FMT_KEYS = {
    "level": "levelname",
    "message": "message",
    "timestamp": "timestamp",
    "logger": "name",
    "function": "funcName",
    "line": "lineno",
}


def fmt(record, keys=FMT_KEYS) -> dict:
    return json.loads(HarvestJSONFormatter(fmt_keys=keys).format(record))


def test_fmt_keys_map_record_attributes():
    out = fmt(make_record("hi %s", ("there",), level=logging.WARNING, name="app"))
    assert out["level"] == "WARNING"
    assert out["message"] == "hi there"
    assert out["logger"] == "app"
    assert out["function"] == "fn"
    assert out["line"] == 10


def test_fmt_keys_order_is_preserved():
    out = fmt(make_record())
    assert list(out)[: len(FMT_KEYS)] == list(FMT_KEYS)


def test_timestamp_is_utc_iso8601():
    record = make_record()
    record.created = 0
    assert fmt(record)["timestamp"] == "1970-01-01T00:00:00+00:00"


def test_message_and_timestamp_always_present_without_fmt_keys():
    out = fmt(make_record("x"), keys={})
    assert out["message"] == "x"
    assert "timestamp" in out


def test_extra_fields_pass_through():
    out = fmt(make_record(job_id=42, user="bob"))
    assert out["job_id"] == 42
    assert out["user"] == "bob"


def test_builtin_record_attributes_are_not_dumped():
    out = fmt(make_record())
    for attr in ("args", "msg", "levelno", "pathname", "process", "thread"):
        assert attr not in out


def test_non_json_serializable_extra_uses_str():
    class Thing:
        def __str__(self):
            return "<thing>"

    assert fmt(make_record(obj=Thing()))["obj"] == "<thing>"


def test_extra_colliding_with_output_field_is_prefixed():
    record = make_record()
    record.level = "spoofed"  # like extra={"level": ...}
    record.logger = "x"
    out = fmt(record)
    assert out["level"] == "INFO"
    assert out["extra_level"] == "spoofed"
    assert out["extra_logger"] == "x"


def test_exc_info_from_live_exception():
    out = fmt(make_record("boom", exc_info=raised(ValueError("bad"))))
    assert out["message"] == "boom"
    assert out["exc_info"].startswith("Traceback")
    assert "ValueError: bad" in out["exc_info"]


def test_exc_info_from_exc_text_after_queueing():
    record = make_record("boom")
    record.exc_text = "Traceback ...\nKeyError: 'k'"
    assert fmt(record)["exc_info"] == "Traceback ...\nKeyError: 'k'"


def test_exc_info_true_outside_except_adds_no_field():
    out = fmt(make_record(exc_info=(None, None, None)))
    assert "exc_info" not in out


def test_stack_info_field():
    record = make_record()
    record.stack_info = "Stack (most recent call last):\n  ..."
    assert fmt(record)["stack_info"].startswith("Stack")


@pytest.mark.parametrize(
    "level, passes",
    [
        (logging.DEBUG, True),
        (logging.INFO, True),
        (logging.WARNING, False),
        (logging.ERROR, False),
        (logging.CRITICAL, False),
    ],
)
def test_non_error_filter(level, passes):
    assert bool(NonErrorFilter().filter(make_record(level=level))) is passes
