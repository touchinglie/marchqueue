"""Tests for marchqueue._queue.MultiTaskQueue."""

from __future__ import annotations

import threading
import time
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool

import pytest

from marchqueue import MultiTaskQueue
from marchqueue._exceptions import InvalidTaskError


def add(a, b):
    return a + b


def record_and_return(value, log):
    log.append(value)
    return value


# ---------------------------------------------------------------------------
# Constructor / validation
# ---------------------------------------------------------------------------


def test_init_defaults(patched_executors):
    queue = MultiTaskQueue()
    try:
        assert queue.max_retries == 3
        assert queue.process_workers >= 1
        assert queue.thread_workers >= 4
    finally:
        queue.shutdown(wait=False)


def test_init_invalid_max_retries(patched_executors):
    with pytest.raises(ValueError):
        MultiTaskQueue(max_retries=-2)


def test_init_custom_values(patched_executors):
    queue = MultiTaskQueue(max_retries=5, process_workers=2, thread_workers=3)
    try:
        assert queue.max_retries == 5
        assert queue.process_workers == 2
        assert queue.thread_workers == 3
    finally:
        queue.shutdown(wait=False)


@pytest.mark.parametrize(
    "bad_task",
    [
        "not a task",
        42,
        None,
        ["only_one"],
        ["a", "b", "c"],
    ],
)
def test_submit_invalid_shape(patched_executors, bad_task):
    queue = MultiTaskQueue(max_retries=0)
    try:
        with pytest.raises(InvalidTaskError):
            queue.submit(bad_task)
    finally:
        queue.shutdown(wait=False)


def test_submit_non_callable(patched_executors):
    queue = MultiTaskQueue(max_retries=0)
    try:
        with pytest.raises(InvalidTaskError, match="callable"):
            queue.submit(["not callable", []])
    finally:
        queue.shutdown(wait=False)


def test_submit_args_not_sequence(patched_executors):
    queue = MultiTaskQueue(max_retries=0)
    try:
        with pytest.raises(InvalidTaskError, match="sequence"):
            queue.submit([add, 5])
    finally:
        queue.shutdown(wait=False)


def test_submit_args_is_string(patched_executors):
    queue = MultiTaskQueue(max_retries=0)
    try:
        with pytest.raises(InvalidTaskError):
            queue.submit([add, "abc"])
    finally:
        queue.shutdown(wait=False)


def test_submit_accepts_tuple_form(patched_executors):
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit((add, (1, 2)))
        queue.join(timeout=5)
        assert queue.pending == 0
    finally:
        queue.shutdown(wait=False)


def test_submit_returns_none(patched_executors):
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        assert queue.submit([add, [1, 2]]) is None
    finally:
        queue.shutdown(wait=False)


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------


def test_execute_single_success(patched_executors):
    queue = MultiTaskQueue(max_retries=3, check_pickle=False)
    try:
        queue.submit([add, [1, 2]])
        queue.join(timeout=5)
        assert queue.pending == 0
        assert queue.failed == []
    finally:
        queue.shutdown(wait=False)


def test_execute_many_success(patched_executors):
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit_many(
            [
                [add, [1, 2]],
                [add, [3, 4]],
                [add, [5, 6]],
            ]
        )
        queue.join(timeout=5)
        assert queue.pending == 0
        assert queue.failed == []
    finally:
        queue.shutdown(wait=False)


def test_fifo_execution_order(patched_executors):
    log: list[int] = []
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit_many([[record_and_return, [i, log]] for i in range(20)])
        queue.join(timeout=10)
        assert log == list(range(20))
    finally:
        queue.shutdown(wait=False)


def test_many_tasks(patched_executors):
    log: list[int] = []
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit_many([[record_and_return, [i, log]] for i in range(50)])
        queue.join(timeout=10)
        assert queue.pending == 0
        assert sorted(log) == list(range(50))
    finally:
        queue.shutdown(wait=False)


# ---------------------------------------------------------------------------
# Retries / failure recording
# ---------------------------------------------------------------------------


def test_failure_with_no_retries(patched_executors):
    calls: list[int] = []

    def fail():
        calls.append(1)
        raise ValueError("boom")

    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit([fail, []])
        queue.join(timeout=5)
        assert len(calls) == 1
        assert queue.pending == 0
        failed = queue.failed
        assert len(failed) == 1
        _, attempt, error = failed[0]
        assert attempt == 0
        assert "ValueError: boom" in error
    finally:
        queue.shutdown(wait=False)


def test_failure_exhausts_retries(patched_executors):
    calls: list[int] = []

    def fail():
        calls.append(1)
        raise RuntimeError("nope")

    queue = MultiTaskQueue(max_retries=2, check_pickle=False)
    try:
        queue.submit([fail, []])
        queue.join(timeout=5)
        # initial attempt + 2 retries
        assert len(calls) == 3
        assert queue.pending == 0
        failed = queue.failed
        assert len(failed) == 1
        _, attempt, error = failed[0]
        assert attempt == 2
        assert "RuntimeError: nope" in error
    finally:
        queue.shutdown(wait=False)


def test_failure_then_success(patched_executors):
    calls: list[int] = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("not yet")
        return "ok"

    queue = MultiTaskQueue(max_retries=5, check_pickle=False)
    try:
        queue.submit([flaky, []])
        queue.join(timeout=5)
        assert len(calls) == 3
        assert queue.pending == 0
        assert queue.failed == []
    finally:
        queue.shutdown(wait=False)


def test_infinite_retries_until_success(patched_executors):
    calls: list[int] = []

    def flaky():
        calls.append(1)
        if len(calls) < 4:
            raise RuntimeError("retry")
        return "done"

    queue = MultiTaskQueue(max_retries=-1, check_pickle=False)
    try:
        queue.submit([flaky, []])
        queue.join(timeout=5)
        assert len(calls) == 4
        assert queue.pending == 0
        assert queue.failed == []
    finally:
        queue.shutdown(wait=False)


def test_multiple_failed_tasks(patched_executors):
    def fail_a():
        raise ValueError("A")

    def fail_b():
        raise ValueError("B")

    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit([fail_a, []])
        queue.submit([fail_b, []])
        queue.join(timeout=5)
        assert queue.pending == 0
        assert len(queue.failed) == 2
    finally:
        queue.shutdown(wait=False)


def test_failed_returns_copy(patched_executors):
    def fail():
        raise ValueError("x")

    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit([fail, []])
        queue.join(timeout=5)

        copy1 = queue.failed
        copy1.clear()
        copy2 = queue.failed
        assert len(copy2) == 1  # internal list unaffected
    finally:
        queue.shutdown(wait=False)


# ---------------------------------------------------------------------------
# Executor routing
# ---------------------------------------------------------------------------


def test_round_robin_routing(patched_executors):
    proc, thread = patched_executors
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        for i in range(4):
            queue.submit([add, [i, 1]])
        queue.join(timeout=5)
        # indices 0,2 -> process; 1,3 -> thread
        assert len(proc.submitted) == 2
        assert len(thread.submitted) == 2
    finally:
        queue.shutdown(wait=False)


def test_unpicklable_routed_to_thread(patched_executors):
    proc, thread = patched_executors
    queue = MultiTaskQueue(max_retries=0, check_pickle=True)
    try:
        lam = lambda x: x + 1  # noqa: E731
        queue.submit([lam, [1]])
        queue.join(timeout=5)
        assert len(proc.submitted) == 0
        assert len(thread.submitted) == 1
    finally:
        queue.shutdown(wait=False)


def test_picklable_routed_to_process(patched_executors):
    proc, thread = patched_executors
    queue = MultiTaskQueue(max_retries=0, check_pickle=True)
    try:
        queue.submit([add, [1, 2]])
        queue.join(timeout=5)
        assert len(proc.submitted) == 1
        assert len(thread.submitted) == 0
    finally:
        queue.shutdown(wait=False)


def test_check_pickle_disabled_sends_lambda_to_process(patched_executors):
    proc, thread = patched_executors
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        lam = lambda x: x  # noqa: E731
        queue.submit([lam, [1]])
        queue.join(timeout=5)
        assert len(proc.submitted) == 1
    finally:
        queue.shutdown(wait=False)


# ---------------------------------------------------------------------------
# BrokenProcessPool handling
# ---------------------------------------------------------------------------


class _BrokenSubmitExecutor:
    def __init__(self, max_workers=None):
        self.submit_count = 0
        self.shutdown_calls: list[bool] = []

    def submit(self, fn, *args, **kwargs):
        self.submit_count += 1
        raise BrokenProcessPool("broken")

    def shutdown(self, wait=True):
        self.shutdown_calls.append(wait)


class _BrokenResultExecutor:
    def __init__(self, max_workers=None):
        self.submit_count = 0
        self.shutdown_calls: list[bool] = []

    def submit(self, fn, *args, **kwargs):
        self.submit_count += 1
        fut: Future = Future()
        fut.set_exception(BrokenProcessPool("worker crashed"))
        return fut

    def shutdown(self, wait=True):
        self.shutdown_calls.append(wait)


def test_broken_pool_on_submit_falls_back_to_thread(monkeypatch):
    from test.conftest import SyncFakeExecutor

    broken = _BrokenSubmitExecutor()
    thread = SyncFakeExecutor()
    monkeypatch.setattr(
        "marchqueue._queue.ProcessPoolExecutor", lambda *a, **kw: broken
    )
    monkeypatch.setattr("marchqueue._queue.ThreadPoolExecutor", lambda *a, **kw: thread)

    queue = MultiTaskQueue(max_retries=3, check_pickle=False)
    try:
        queue.submit([add, [1, 2]])
        queue.join(timeout=5)
        assert broken.submit_count >= 1
        assert len(thread.submitted) >= 1
        assert queue.pending == 0
        assert queue.failed == []
    finally:
        queue.shutdown(wait=False)


def test_broken_pool_on_result_falls_back_to_thread(monkeypatch):
    from test.conftest import SyncFakeExecutor

    broken = _BrokenResultExecutor()
    thread = SyncFakeExecutor()
    monkeypatch.setattr(
        "marchqueue._queue.ProcessPoolExecutor", lambda *a, **kw: broken
    )
    monkeypatch.setattr("marchqueue._queue.ThreadPoolExecutor", lambda *a, **kw: thread)

    queue = MultiTaskQueue(max_retries=3, check_pickle=False)
    try:
        queue.submit([add, [1, 2]])
        queue.join(timeout=5)
        assert len(thread.submitted) >= 1
        assert queue.pending == 0
        assert queue.failed == []
    finally:
        queue.shutdown(wait=False)


def test_broken_pool_persists(monkeypatch):
    from test.conftest import SyncFakeExecutor

    broken = _BrokenSubmitExecutor()
    thread = SyncFakeExecutor()
    monkeypatch.setattr(
        "marchqueue._queue.ProcessPoolExecutor", lambda *a, **kw: broken
    )
    monkeypatch.setattr("marchqueue._queue.ThreadPoolExecutor", lambda *a, **kw: thread)

    queue = MultiTaskQueue(max_retries=1, check_pickle=False)
    try:
        queue.submit([add, [1, 2]])
        queue.join(timeout=5)
        first_count = broken.submit_count

        queue.submit([add, [3, 4]])
        queue.join(timeout=5)
        # Process pool must not be touched again after it broke.
        assert broken.submit_count == first_count
    finally:
        queue.shutdown(wait=False)


# ---------------------------------------------------------------------------
# join / pending / shutdown
# ---------------------------------------------------------------------------


def _make_blocking_executors(proc, thread):
    block = threading.Event()

    for ex in (proc, thread):
        original = ex.submit

        def blocking_submit(fn, *args, _orig=original, _block=block, **kwargs):
            _block.wait(timeout=5)
            return _orig(fn, *args, **kwargs)

        ex.submit = blocking_submit

    return block


def test_join_timeout(patched_executors):
    proc, thread = patched_executors
    block = _make_blocking_executors(proc, thread)

    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit([add, [1, 2]])
        with pytest.raises(TimeoutError):
            queue.join(timeout=0.05)
        # release so shutdown can finish
        block.set()
        queue.join(timeout=5)
    finally:
        block.set()
        queue.shutdown(wait=False)


def test_join_zero_timeout(patched_executors):
    proc, thread = patched_executors
    block = _make_blocking_executors(proc, thread)

    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit([add, [1, 2]])
        with pytest.raises(TimeoutError):
            queue.join(timeout=0)
    finally:
        block.set()
        queue.shutdown(wait=False)


def test_join_waits_for_retries(patched_executors):
    calls: list[int] = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("retry")
        return "ok"

    queue = MultiTaskQueue(max_retries=5, check_pickle=False)
    try:
        queue.submit([flaky, []])
        queue.join(timeout=5)
        assert len(calls) == 3
        assert queue.pending == 0
    finally:
        queue.shutdown(wait=False)


def test_pending_is_zero_initially(patched_executors):
    queue = MultiTaskQueue(max_retries=0)
    try:
        assert queue.pending == 0
    finally:
        queue.shutdown(wait=False)


def test_shutdown_wait_true(patched_executors):
    proc, thread = patched_executors
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    queue.submit([add, [1, 2]])
    queue.join(timeout=5)
    queue.shutdown(wait=True)
    assert proc.shutdown_calls == [True]
    assert thread.shutdown_calls == [True]


def test_shutdown_wait_true_completes_all(patched_executors):
    calls: list[int] = []

    def record():
        calls.append(1)

    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    for _ in range(10):
        queue.submit([record, []])
    queue.shutdown(wait=True)
    assert len(calls) == 10


def test_shutdown_wait_false(patched_executors):
    proc, thread = patched_executors
    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    queue.shutdown(wait=False)
    assert proc.shutdown_calls == [False]
    assert thread.shutdown_calls == [False]


def test_shutdown_wait_false_with_queued_tasks(monkeypatch):
    """shutdown(wait=False) discards queued-but-not-started tasks."""
    from test.conftest import SyncFakeExecutor

    block = threading.Event()
    started = threading.Event()

    def blocking_add(a, b):
        # Runs inside SyncFakeExecutor.submit AFTER `submitted` is recorded.
        started.set()
        block.wait(timeout=10)
        return a + b

    proc = SyncFakeExecutor()
    thread = SyncFakeExecutor()
    monkeypatch.setattr(
        "marchqueue._queue.ProcessPoolExecutor", lambda *a, **kw: proc
    )
    monkeypatch.setattr(
        "marchqueue._queue.ThreadPoolExecutor", lambda *a, **kw: thread
    )

    queue = MultiTaskQueue(max_retries=0, check_pickle=False)
    try:
        queue.submit([blocking_add, [1, 2]])

        assert started.wait(timeout=2), "scheduler never picked up the first task"
        assert proc.submitted or thread.submitted

        queue.submit([add, [3, 4]])
        queue.submit([add, [5, 6]])
        assert queue.pending == 3

        t = threading.Thread(target=lambda: queue.shutdown(wait=False))
        t.start()
        time.sleep(0.2)  # let shutdown clear the queue before unblocking

        # Two queued tasks must have been dropped; only the running one remains.
        assert queue.pending == 1

        block.set()
        t.join(timeout=5)
        assert not t.is_alive()
    finally:
        # Ensure the scheduler thread can exit even if an assertion fires early.
        block.set()
        if queue._scheduler.is_alive():
            queue._scheduler.join(timeout=2)