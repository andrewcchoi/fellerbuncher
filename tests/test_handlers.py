import logging
import pickle
import queue

from conftest import make_record, raised

from fellerbuncher.handlers import StructuredQueueHandler, has_exception


def prepare(record):
    return StructuredQueueHandler(queue.Queue()).prepare(record)


def test_merges_args_into_message():
    p = prepare(make_record("job %s/%d", ("a", 7)))
    assert p.msg == p.message == "job a/7"
    assert p.args is None


def test_traceback_moves_to_exc_text_not_message():
    p = prepare(make_record("boom", exc_info=raised(ZeroDivisionError("x"))))
    assert p.message == "boom"
    assert p.exc_info is None
    assert p.exc_text.startswith("Traceback")
    assert "ZeroDivisionError: x" in p.exc_text


def test_existing_exc_text_is_kept():
    record = make_record("boom", exc_info=raised(ValueError()))
    record.exc_text = "cached"
    assert prepare(record).exc_text == "cached"


def test_stack_info_is_kept():
    record = make_record()
    record.stack_info = "Stack (most recent call last): ..."
    assert prepare(record).stack_info == "Stack (most recent call last): ..."


def test_exc_info_true_outside_except_yields_no_exc_text():
    p = prepare(make_record(exc_info=(None, None, None)))
    assert p.exc_text is None
    assert p.exc_info is None


def test_original_record_is_not_mutated():
    exc = raised(ValueError())
    args = (object(),)
    record = make_record("m %s", args, exc_info=exc)
    prepare(record)
    assert record.args is args
    assert record.exc_info is exc
    assert record.exc_text is None


def test_prepared_record_is_picklable():
    p = prepare(make_record("m %s", (object(),), exc_info=raised(ValueError())))
    restored = pickle.loads(pickle.dumps(p))
    assert "ValueError" in restored.exc_text


def test_has_exception():
    assert has_exception(make_record(exc_info=raised(ValueError())))
    assert not has_exception(make_record(exc_info=None))
    assert not has_exception(make_record(exc_info=(None, None, None)))


def test_text_formatter_still_renders_traceback():
    p = prepare(make_record("boom", level=logging.ERROR, exc_info=raised(KeyError("k"))))
    text = logging.Formatter("%(levelname)s %(message)s").format(p)
    assert text.startswith("ERROR boom\nTraceback")
    assert "KeyError: 'k'" in text
