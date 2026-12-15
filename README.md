# marchqueue

**marchqueue** is an unbounded, FIFO task queue that runs submitted callables
across a mixed process-pool / thread-pool executor, with automatic retry on
failure. To sum up, a lib aims to make queues of functions efficiently. 

## Features

- Unbounded queue: no capacity limit on submitted tasks.
- FIFO ordering across task submissions.
- Mixed execution: tasks are scheduled round-robin across a
  `ProcessPoolExecutor` and a `ThreadPoolExecutor`.
- Automatic retry: configurable retry count, including infinite retries.
- Safe handling of unpicklable callables: they are transparently routed to
  the thread pool.

## Install

For most of users, type in your console:
```bash
pip install marchqueue
```

For contributors, see [DEVELOP.md](./DEVELOP.md)

## Usage

```python
from marchqueue import MultiTaskQueue

def add(a, b):
    return a + b

queue = MultiTaskQueue(max_retries=3)
queue.submit([add, [1, 2]])
queue.submit_many([
    [add, [3, 4]],
    [add, [5, 6]],
])

queue.join()

if queue.failed:
    print(queue.failed)

queue.shutdown()
```

## Lib Directory Structure

```
marchqueue/
├── LICENSE
├── README.md
├── DEVELOP.md
├── pyproject.toml
├── test/
└── src/
    └── marchqueue/
        ├── __init__.py 
        ├── _version.py
        ├── _exceptions.py
        ├── _types.py
        ├── _pickle.py
        ├── _worker.py
        └── _queue.py 
```