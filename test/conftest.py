"""Shared fixtures for marchqueue tests."""

from __future__ import annotations

from concurrent.futures import Future

import pytest


class SyncFakeExecutor:
    """A fake executor that runs submitted work synchronously.

    Keeps submission records so tests can assert which pool was used.
    """

    def __init__(self, max_workers: int | None = None) -> None:
        self.max_workers = max_workers
        self.submitted: list[tuple[object, tuple, dict]] = []
        self.shutdown_calls: list[bool] = []

    def submit(self, fn, *args, **kwargs):
        self.submitted.append((fn, args, kwargs))
        fut: Future = Future()
        try:
            fut.set_result(fn(*args, **kwargs))
        except BaseException as exc:  # noqa: BLE001
            fut.set_exception(exc)
        return fut

    def shutdown(self, wait: bool = True) -> None:
        self.shutdown_calls.append(wait)


@pytest.fixture
def patched_executors(monkeypatch):
    """Replace Process/ThreadPoolExecutor in marchqueue._queue with fakes."""
    proc = SyncFakeExecutor()
    thread = SyncFakeExecutor()

    monkeypatch.setattr(
        "marchqueue._queue.ProcessPoolExecutor",
        lambda *a, **kw: proc,
    )
    monkeypatch.setattr(
        "marchqueue._queue.ThreadPoolExecutor",
        lambda *a, **kw: thread,
    )
    return proc, thread
