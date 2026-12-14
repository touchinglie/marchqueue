"""Tests for marchqueue._pickle.can_pickle."""

from __future__ import annotations

from marchqueue._pickle import can_pickle


def module_level_fn():
    return 1


def test_can_pickle_primitives():
    assert can_pickle(42) is True
    assert can_pickle(3.14) is True
    assert can_pickle("hello") is True
    assert can_pickle(True) is True
    assert can_pickle(None) is True


def test_can_pickle_containers():
    assert can_pickle([1, 2, 3]) is True
    assert can_pickle((1, 2)) is True
    assert can_pickle({"a": 1}) is True


def test_can_pickle_module_level_function():
    assert can_pickle(module_level_fn) is True


def test_cannot_pickle_lambda():
    assert can_pickle(lambda x: x) is False


def test_cannot_pickle_local_function():
    def inner():
        return 1

    assert can_pickle(inner) is False


def test_cannot_pickle_container_with_lambda():
    assert can_pickle([lambda: 1]) is False
