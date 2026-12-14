"""Tests for marchqueue._worker.worker."""

from __future__ import annotations

from marchqueue._worker import worker


def add(a: int, b: int) -> int:
    return a + b


def test_worker_success():
    ok, value = worker(add, [1, 2])
    assert ok is True
    assert value == 3


def test_worker_no_args():
    ok, value = worker(lambda: "hi", [])
    assert ok is True
    assert value == "hi"


def test_worker_multiple_args():
    ok, value = worker(lambda a, b, c: a * b * c, [2, 3, 4])
    assert ok is True
    assert value == 24


def test_worker_value_error():
    def bad():
        raise ValueError("wrong")

    ok, value = worker(bad, [])
    assert ok is False
    assert value == "ValueError: wrong"


def test_worker_type_error():
    def bad(x):
        raise TypeError("type")

    ok, value = worker(bad, [1])
    assert ok is False
    assert value == "TypeError: type"


def test_worker_catches_keyboard_interrupt():
    def bad():
        raise KeyboardInterrupt("stop")

    ok, value = worker(bad, [])
    assert ok is False
    assert "KeyboardInterrupt" in value


def test_worker_catches_system_exit():
    def bad():
        raise SystemExit(1)

    ok, value = worker(bad, [])
    assert ok is False
    assert "SystemExit" in value
