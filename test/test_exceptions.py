"""Tests for marchqueue._exceptions."""

from __future__ import annotations
import pytest

from marchqueue._exceptions import (
    InfiniteRetryError,
    InvalidTaskError,
    MarchQueueError,
)


def test_marchqueueerror_is_exception():
    assert issubclass(MarchQueueError, Exception)


def test_invalid_task_error_hierarchy():
    assert issubclass(InvalidTaskError, MarchQueueError)
    assert issubclass(InvalidTaskError, TypeError)


def test_infinite_retry_error_hierarchy():
    assert issubclass(InfiniteRetryError, MarchQueueError)


def test_invalid_task_error_message():
    with pytest.raises(InvalidTaskError, match="bad shape"):
        raise InvalidTaskError("bad shape")


def test_infinite_retry_error_message():
    with pytest.raises(InfiniteRetryError, match="stuck"):
        raise InfiniteRetryError("stuck")
