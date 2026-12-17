"""Masking and status reading at their edges: forgotten secrets, broken records, odd numbers."""

from __future__ import annotations

import logging

from aiohikvision.isapi.wire import faults
from aiohikvision.isapi.wire.scrub import LOG_SCRUBBER, ScrubbingFilter, scrubbed_logger


def _record(message: str, *args: object) -> logging.LogRecord:
    return logging.LogRecord("aiohikvision.test", logging.INFO, __file__, 1, message, args, None)


def test_forgotten_secrets_are_shown_again() -> None:
    flt = ScrubbingFilter()
    flt.remember("hunter22")
    flt.forget("hunter22")
    record = _record("password %s", "hunter22")
    assert flt.filter(record)
    assert record.getMessage() == "password hunter22"


def test_a_record_that_cannot_be_formatted_is_kept_as_it_is() -> None:
    flt = ScrubbingFilter()
    flt.remember("hunter22")
    record = _record("%d logins", "hunter22")
    assert flt.filter(record)
    # Left to logging, which reports the bad arguments itself
    assert record.args == ("hunter22",)


def test_a_logger_gets_the_filter_once() -> None:
    first = scrubbed_logger("aiohikvision.test.scrub")
    again = scrubbed_logger("aiohikvision.test.scrub")
    assert again is first
    assert first.filters.count(LOG_SCRUBBER) == 1


def test_lock_numbers_that_are_no_numbers_are_ignored() -> None:
    xml = faults.read_status(
        "<userCheck><unlockTime>soon</unlockTime><retryLoginTime>-</retryLoginTime></userCheck>"
    )
    assert (xml.unlock_seconds, xml.retries_left) == (None, None)
    as_json = faults.read_status('{"unlockTime": [60], "retryTimes": null}')
    assert (as_json.unlock_seconds, as_json.retries_left) == (None, None)


def test_broken_json_reads_as_an_empty_status() -> None:
    assert faults.read_status("{not json") == faults.DeviceStatus()


def test_method_not_allowed_is_unsupported() -> None:
    fault = faults.classify(405, "")
    assert isinstance(fault, faults.Unsupported)
    assert str(fault) == "HTTP 405"


def test_a_log_masks_a_secret_inside_a_markup_name_too() -> None:
    """A log line need not stay a document: a secret is masked even inside a tag or key name."""
    flt = ScrubbingFilter()
    flt.remember("tok3n")
    record = logging.LogRecord(
        "x", logging.INFO, __file__, 1, '<a_tok3n_b>1</a_tok3n_b> {"k_tok3n": 1}', (), None
    )
    flt.filter(record)
    assert "tok3n" not in record.getMessage()
