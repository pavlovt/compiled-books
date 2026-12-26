# Concurrency

Node gives you one concurrency model and makes it the default: a single thread, an event loop, and promises. Python gives you four, and leaves the choice to you: threads, processes, `asyncio` coroutines and, since 3.14, subinterpreters in the standard library. A free-threaded build of CPython adds a fifth variation, threads without the GIL. This chapter covers each of them, shows where each one helps and where it does not, and ends with a table for choosing.

All output in this chapter comes from CPython 3.15.2 on Windows; the free-threaded results come from the free-threaded build of the same version. Timings were measured on the author's machine, a 20-core desktop. Yours will differ, but the ratios between them are the point.

## I/O-bound or CPU-bound

Chapter 1 introduced the **global interpreter lock**: in the standard CPython build, only one thread at a time executes Python bytecode. A thread releases the GIL whenever it blocks on I/O (a socket read, a file write, `time.sleep`), and many C extensions release it during long computations. That one fact sorts every workload into two kinds:

- **I/O-bound** work spends most of its time waiting: HTTP calls, database queries, reading files, waiting for a subprocess. Threads and `asyncio` both speed it up, because while one task waits, another runs.
- **CPU-bound** work spends its time computing in Python: parsing, number crunching, image processing in pure Python. In the standard build, threads do not speed it up; you need several processes, several interpreters or the free-threaded build.

To decide which kind you have, measure. `time.perf_counter()` is the clock for that: monotonic, with the highest available resolution (`time.time()` can jump when the system clock is adjusted). Here ten fake downloads, each "waiting on the network" for 0.2 seconds, run one after another and then on ten threads:

```python
import time
from concurrent.futures import ThreadPoolExecutor

def fetch(url):
    time.sleep(0.2)          # stands in for a network call
    return len(url)

urls = [f"https://example.com/{i}" for i in range(10)]

start = time.perf_counter()
sizes = [fetch(u) for u in urls]
print(f"serial:  {time.perf_counter() - start:.1f} s")

start = time.perf_counter()
with ThreadPoolExecutor(max_workers=10) as pool:
    sizes = list(pool.map(fetch, urls))
print(f"threads: {time.perf_counter() - start:.1f} s")
```

```text
serial:  2.0 s
threads: 0.2 s
```

If the work were computing instead of sleeping, the threaded version would take as long as the serial one. When a program is slow and you don't know why, `python -m cProfile -s cumtime script.py` shows whether the time goes into waiting (socket and `select` calls) or into your own functions.

> **Coming from JS/TS.** Node hides threads from you: `fs` and DNS calls run on libuv's thread pool, and your JavaScript runs on one thread. Python exposes real OS threads to your code, and the GIL keeps them from running Python bytecode in parallel. In both, waiting is cheap to overlap and computing is not.

## Threads

`threading.Thread` runs a function in a new OS thread. `start()` begins it and `join()` waits for it to finish:

```python
>>> import threading, time
>>> def download(name, seconds):
...     time.sleep(seconds)
...     who = threading.current_thread().name
...     print(f"{name} done in {who}")
...
>>> t = threading.Thread(target=download,
...                      args=("a.csv", 0.1), name="dl-1")
>>> t.start()
>>> t.is_alive()
True
>>> t.join()
a.csv done in dl-1
>>> t.is_alive()
False
```

A thread has no return value; to get results out, put them in a shared structure or, better, use an executor (below), which wraps each call in a future. An exception in a thread does not reach the code that started it: `threading.excepthook` prints `Exception in thread Thread-1 (boom):` and the traceback to stderr, the thread dies, and the main thread carries on as if nothing happened.

The interpreter waits for all non-daemon threads before it exits. A **daemon** thread (`Thread(..., daemon=True)`) is killed abruptly when no non-daemon threads remain, in the middle of whatever it was doing, so use daemon threads only for work that is safe to abandon, such as a background heartbeat, never for writing files.

> **Coming from JS/TS.** The nearest Node equivalent is `worker_threads`, but a worker has its own isolated JavaScript heap and communicates by messages. Python threads share every object in the process, which makes them easy to start and easy to get wrong.

## Race conditions and locks

Sharing objects between threads brings back the classic bug: a **read-modify-write** sequence interrupted between the read and the write. `time.sleep(0)` gives up the rest of the thread's time slice, which makes the window easy to hit:

```python
import threading
import time

count = 0

def work(n):
    global count
    for _ in range(n):
        current = count
        time.sleep(0)       # let another thread run here
        count = current + 1

threads = [threading.Thread(target=work, args=(1000,))
           for _ in range(4)]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("lost updates:", count < 4000)
```

```text
lost updates: True
```

Three runs gave counts of 1259, 1360 and 1103 instead of 4000. Without the `sleep(0)`, a tight loop of `count += 1` on four threads gave the correct 400 000 in every run on the standard build, because the GIL is switched only at certain points in the bytecode (and every 5 ms, `sys.getswitchinterval()`). That is luck, not a guarantee: `count += 1` is still a separate load, add and store, a slower loop body or a different interpreter version changes the timing, and the free-threaded build loses updates immediately (see below).

The fix is a `threading.Lock` around the critical section. A lock is a context manager: `with lock:` acquires it and releases it on the way out, even on an exception. With this version of `work`, the same script prints `4000` every time:

```python
lock = threading.Lock()

def work(n):
    global count
    for _ in range(n):
        with lock:
            current = count
            time.sleep(0)
            count = current + 1
```

A `Lock` is not re-entrant: a thread that holds it and tries to acquire it again waits for itself forever. `acquire(timeout=...)` shows it without hanging. An `RLock` counts acquisitions by the owning thread, so a method holding the lock can call another method that takes it too:

```python
>>> lock = threading.Lock()
>>> lock.acquire()
True
>>> lock.acquire(timeout=0.1)     # same thread, again
False
>>> lock.release()
>>> rlock = threading.RLock()
>>> rlock.acquire(), rlock.acquire()
(True, True)
>>> rlock.release(); rlock.release()
```

Single operations on built-in containers, such as `list.append`, `dict[key] = value` or `deque.popleft`, are safe to call from several threads in both builds. Sequences of them, check-then-act (`if key not in d: d[key] = ...`) and `+=` on shared names are not. When code must hold two locks at once, always acquire them in the **same global order** across every thread to prevent two-thread deadlocks (thread A holding L1 waiting on L2 while thread B holds L2 waiting on L1).

## Coordinating threads

An `Event` is a flag that threads can wait on. One thread calls `set()`, and every thread blocked in `wait()` wakes up:

```python
import threading
import time

ready = threading.Event()

def worker():
    print("worker: waiting")
    ready.wait()
    print("worker: go")

t = threading.Thread(target=worker)
t.start()
time.sleep(0.1)
print("main: setting")
ready.set()
t.join()
```

```text
worker: waiting
main: setting
worker: go
```

`wait(timeout)` returns `False` if the timeout expires first. That makes an event the standard way to stop a background loop: `while not stop.wait(5.0): do_work()` runs every five seconds and exits promptly when another thread calls `stop.set()`. Python has no way to kill a thread from outside; threads must cooperate.

For passing work between threads, use `queue.Queue`. It does its own locking, `put` blocks when a bounded queue is full (back-pressure for a fast producer) and `get` blocks when it is empty. Since 3.13, `shutdown()` closes the queue: consumers drain what is left, and then `get` raises `queue.ShutDown`, so there is no need for sentinel values:

```python
import queue
import threading

def consumer(q, results):
    while True:
        try:
            item = q.get()
        except queue.ShutDown:
            return
        results.append(item * 2)

q = queue.Queue(maxsize=5)
results = []
workers = [threading.Thread(target=consumer,
                            args=(q, results))
           for _ in range(3)]
for w in workers:
    w.start()
for n in range(20):
    q.put(n)        # blocks while the queue is full
q.shutdown()
for w in workers:
    w.join()
print(len(results), sum(results))
```

```text
20 380
```

In older code you will see one `None` put on the queue per consumer, each consumer returning when it gets one, and `q.task_done()` with `q.join()` to wait until every item has been processed.

**Thread-local data** gives each thread its own value for the same attribute. It is how libraries keep a per-thread database connection or request context:

```python
>>> local = threading.local()
>>> local.name = "main"
>>> def show():
...     local.name = threading.current_thread().name
...     print(local.name)
...
>>> t = threading.Thread(target=show, name="other")
>>> t.start(); t.join()
other
>>> local.name
'main'
```

For code that may also run under `asyncio`, use `contextvars.ContextVar` instead: it is per thread *and* per asyncio task, which is how FastAPI and logging libraries keep request-scoped state.

## `concurrent.futures`

Creating threads by hand is rarely necessary. `concurrent.futures.ThreadPoolExecutor` keeps a pool of worker threads and gives you two ways to use it. `pool.map(fn, items)` returns results in the order of the inputs, as the first example in this chapter showed. `pool.submit(fn, *args)` returns a **future**, an object that will hold the result or the exception, and `as_completed` yields futures as they finish:

```python
>>> from concurrent.futures import (ThreadPoolExecutor,
...                                 as_completed)
>>> def work(n):
...     time.sleep(0.1 * n)
...     if n == 2:
...         raise ValueError(f"bad input {n}")
...     return n * 10
...
>>> with ThreadPoolExecutor(4) as pool:
...     futures = {pool.submit(work, n): n
...                for n in (3, 1, 2)}
...     for f in as_completed(futures):
...         n = futures[f]
...         try:
...             print(n, "->", f.result())
...         except ValueError as e:
...             print(n, "failed:", e)
...
1 -> 10
2 failed: bad input 2
3 -> 30
```

An exception in the worker is stored in the future and raised again by `f.result()` in the thread that asks; `f.exception()` returns it without raising. With `map`, the exception is raised when iteration reaches the failed item: `pool.map(work, [1, 2, 3])` yields `10` and then raises `ValueError: bad input 2`, and the results after it are lost.

The `with` block calls `pool.shutdown(wait=True)` on exit, so it waits for every submitted task. The default `max_workers` is `min(32, os.process_cpu_count() + 4)`, sized for I/O-bound work; set it explicitly when you are calling a service that limits concurrent connections.

> **Coming from JS/TS.** A `concurrent.futures.Future` is close to a promise you can block on: `f.result()` is a synchronous `await`. `as_completed` resembles awaiting promises in the order they settle. Unlike a promise, a future that has not started yet can be cancelled with `f.cancel()`.

## Processes

For CPU-bound work in the standard build, use several processes: each has its own interpreter and its own GIL, so they run truly in parallel. `ProcessPoolExecutor` has the same API as the thread pool. Here a deliberately naive prime counter runs four times, serially, on four threads, on four processes, and on four subinterpreters (covered at the end of the chapter), with pool startup included in each time:

```python
import sys
import time
from concurrent.futures import (InterpreterPoolExecutor,
                                ProcessPoolExecutor,
                                ThreadPoolExecutor)

def count_primes(limit):
    found = 0
    for n in range(2, limit):
        if all(n % d for d in range(2, int(n ** 0.5) + 1)):
            found += 1
    return found

def timed(label, pool=None):
    jobs = [200_000] * 4
    start = time.perf_counter()
    if pool is None:
        result = sum(map(count_primes, jobs))
    else:
        with pool:
            result = sum(pool.map(count_primes, jobs))
    elapsed = time.perf_counter() - start
    print(f"{label:<13}{elapsed:5.2f} s  {result}")

if __name__ == "__main__":
    print("GIL enabled:", sys._is_gil_enabled())
    timed("serial")
    timed("threads", ThreadPoolExecutor(4))
    timed("processes", ProcessPoolExecutor(4))
    timed("interpreters", InterpreterPoolExecutor(4))
```

```text
GIL enabled: True
serial        0.73 s  71936
threads       0.72 s  71936
processes     0.33 s  71936
interpreters  0.25 s  71936
```

Threads gain nothing. Processes are about twice as fast, not four times, because starting four Python processes and sending work to them costs time; with more work per job the ratio approaches the number of cores.

Three rules come with processes.

**Everything crossing the boundary is pickled.** The function, its arguments and its result are serialised with `pickle` (Chapter 11) and sent through a pipe. Module-level functions pickle by name; lambdas, nested functions, open files, locks and sockets do not. Mapping a lambda over a process pool fails with `_pickle.PicklingError` (`"Can't pickle <function <lambda> ...>: it's not found as __main__.<lambda>"`). Large arguments are copied for every call, so send file names or ranges, not big lists.

**The main module needs the `if __name__ == "__main__":` guard.** On Windows and macOS the default **start method** is `spawn`: each worker starts a fresh interpreter and imports your main module to find the function. Without the guard, that import would create a pool of its own. Python detects this and raises `RuntimeError` in each child ("An attempt has been made to start a new process before the current process has finished its bootstrapping phase"), and the parent gets `BrokenProcessPool`. On Linux the default was `fork` until 3.13, and is `forkserver` since 3.14; it needs the guard too. Write it in every script that uses processes.

**Processes are expensive to start.** On the author's machine, creating a four-worker pool and running four trivial calls took about 1 ms with threads and 130 to 140 ms with processes. Create one pool and reuse it; don't create one per request.

Processes share nothing by default. When they must, the `multiprocessing` module offers `Queue` and `Pipe` for messages, `Value` and `Array` for C types in shared memory (with a lock: `with total.get_lock(): total.value += n`), `multiprocessing.shared_memory` for raw buffers (useful with NumPy) and `Manager` for proxy objects served by a separate process. These objects must be passed to `Process(target=..., args=...)` or to the pool's `initializer`; sent as an ordinary task argument, a `Value` fails with `RuntimeError: Synchronized objects should only be shared between processes through inheritance`.

Prefer the pool and return values to shared state: a pure function from arguments to a result is easy to test and has no races.

> **Coming from JS/TS.** `ProcessPoolExecutor` plays the role of a pool of `worker_threads` or of `child_process.fork` with messages: separate heaps, structured-clone-like copying (pickle here), and a startup cost. The `__main__` guard has no Node equivalent, because a worker loads its own entry file, not yours.

## The free-threaded build

The free-threaded build (PEP 703, experimental in 3.13 and officially supported since 3.14) is a separate CPython binary without the GIL. uv installs it as `3.15t`, next to the standard build:

```bash
uv python install 3.15t
uv run --python 3.15t python -c \
    "import sys; print(sys._is_gil_enabled())"
```

The executable is called `python3.15t`. `sys._is_gil_enabled()` returns `False` in it. You can turn the GIL back on with `PYTHON_GIL=1` or `-X gil=1`, which is useful for checking whether a bug is a race. The same prime-counting script, run with it:

```bash
python3.15t cpu.py
```

```text
GIL enabled: False
serial        0.93 s  71936
threads       0.22 s  71936
processes     0.47 s  71936
interpreters  0.71 s  71936
```

Four threads now run in parallel, faster than four processes because there is no startup or pickling cost. Serial code is somewhat slower than on the standard build (the serial time varied between 0.75 and 0.93 s over several runs, against 0.70 to 0.77 s with the GIL): reference counting and the built-in types need atomic operations and per-object locks.

What changes for your code:

- **Races become visible.** The plain `count += 1` loop that never lost an update on the standard build printed 106 132, 105 263 and 114 474 instead of 400 000 here. Code that was "correct by GIL" was always wrong; now it fails. Lock shared state.
- **Built-in types stay safe** for single operations: `list.append` or `dict` assignment from several threads does not corrupt the object.
- **C extensions must declare support.** Importing an extension module that has not declared that it can run without the GIL turns the GIL back on for the whole process, with a `RuntimeWarning` naming the module. Look for wheels tagged `cp315t` on PyPI; the scientific stack (NumPy, SciPy, pandas) and many popular packages publish them, but check every native dependency.

It is worth it when you have CPU-bound Python code that parallelises naturally and would otherwise need processes with large data to copy between them. For I/O-bound services, scripts and most web backends, the standard build is still the better default.

## `asyncio` and the event loop

`asyncio` is Python's equivalent of Node's model: one thread, an event loop, and functions that suspend at `await` while waiting for I/O. A function defined with `async def` is a **coroutine function**. Calling it does not run it; it returns a **coroutine object**, which runs only when something awaits it or schedules it on a loop:

```python
>>> import asyncio
>>> async def greet(name):
...     await asyncio.sleep(0.1)
...     return f"hello {name}"
...
>>> coro = greet("ada")
>>> coro
<coroutine object greet at 0x0000027FA23617D0>
>>> asyncio.run(coro)
'hello ada'
```

A coroutine that is created and never awaited does nothing, and Python reports it when the object is collected: `RuntimeWarning: coroutine 'greet' was never awaited`. That warning almost always means a missing `await`.

There is no loop running by default. `asyncio.run(main())` creates a loop, runs the coroutine to completion, cancels anything left over and closes the loop; call it once, at the entry point of the program. `await` is allowed only inside `async def`; at the top of a script it is a `SyntaxError` (`'await' outside function`). For experimenting, `python -m asyncio` starts a REPL with a loop running, where top-level `await` works:

```text
asyncio REPL 3.15.2 (tags/v3.15.2:5e58eaa, ...) on win32
Use "await" directly instead of "asyncio.run()".
>>> import asyncio
>>> await asyncio.sleep(0.1, result="done")
'done'
```

> **Coming from JS/TS.** A promise starts running when it is created, and `await` only waits for it. A coroutine is lazy: `greet("ada")` without `await` is like a function you forgot to call. And Node runs its event loop for you around the whole program, while Python needs `asyncio.run`. ES modules allow top-level `await`; Python scripts do not.

### Tasks: running coroutines concurrently

Awaiting coroutines one after another runs them one after another. To run them concurrently, wrap them in **tasks** with `asyncio.create_task`, which schedules the coroutine on the loop immediately, or use `asyncio.gather`:

```python
import asyncio
import time

async def job(name, delay):
    await asyncio.sleep(delay)
    return name

async def main():
    start = time.perf_counter()
    a = await job("a", 0.2)
    b = await job("b", 0.2)
    print(a, b, f"{time.perf_counter() - start:.1f} s")
    start = time.perf_counter()
    ta = asyncio.create_task(job("a", 0.2))
    tb = asyncio.create_task(job("b", 0.2))
    print(await ta, await tb,
          f"{time.perf_counter() - start:.1f} s")
    start = time.perf_counter()
    res = await asyncio.gather(job("a", 0.2), job("b", 0.2))
    print(res, f"{time.perf_counter() - start:.1f} s")

asyncio.run(main())
```

```text
a b 0.4 s
a b 0.2 s
['a', 'b'] 0.2 s
```

A task is a future that drives a coroutine. Await it to get its result; `task.cancel()`, `task.done()` and `task.result()` work as on a thread-pool future. The loop keeps only a **weak reference** to tasks, so a task you create and drop (`asyncio.create_task(send_email())` with the result unused) can be garbage-collected before it finishes. Keep a reference, or better, use a `TaskGroup`, which keeps them for you.

### `TaskGroup`: structured concurrency

`gather` has a weakness: if one coroutine fails, `gather` raises its exception, but the others keep running, unsupervised. `asyncio.TaskGroup` (3.11) ties the tasks to a block. The block does not exit until every task is done; if one fails, the group cancels the rest and raises an `ExceptionGroup` with every error, which you handle with `except*` (Chapter 7):

```python
import asyncio

async def fetch(i):
    await asyncio.sleep(0.1 * i)
    if i % 2:
        raise ValueError(f"bad item {i}")
    return i

async def main():
    try:
        async with asyncio.TaskGroup() as tg:
            tasks = [tg.create_task(fetch(i))
                     for i in range(5)]
    except* ValueError as group:
        for exc in group.exceptions:
            print("failed:", exc)
    print([t.cancelled() for t in tasks])

asyncio.run(main())
```

```text
failed: bad item 1
[False, False, True, True, True]
```

Task 0 finished, task 1 failed after 0.1 seconds, and tasks 2 to 4 were cancelled before they could fail, so only one error was collected. Use `TaskGroup` for new code; use `gather` when you want results in a list and are happy for failures to stop only the `await`, or `gather(..., return_exceptions=True)` to collect every result and every exception.

> **Coming from JS/TS.** `gather` is `Promise.all` and `gather(..., return_exceptions=True)` is `Promise.allSettled`. `TaskGroup` has no direct JS counterpart: `Promise.all` rejects on the first failure but leaves the other promises running, with no way to stop them. A task group cancels them.

### Timeouts and cancellation

`asyncio.timeout(seconds)` is an async context manager that cancels the code inside it when time runs out and raises `TimeoutError` (the built-in one) at the block. Cancellation works by raising `asyncio.CancelledError` inside the coroutine at the `await` where it is suspended, so `finally` blocks and `async with` exits run as usual:

```python
import asyncio

async def slow():
    try:
        await asyncio.sleep(10)
    finally:
        print("slow: cleaning up")

async def main():
    try:
        async with asyncio.timeout(0.2):
            await slow()
    except TimeoutError:
        print("timed out")
    task = asyncio.create_task(slow())
    await asyncio.sleep(0.1)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("cancelled:", task.cancelled())

asyncio.run(main())
```

```text
slow: cleaning up
timed out
slow: cleaning up
cancelled: True
```

`CancelledError` derives from `BaseException`, not `Exception`, precisely so that `except Exception:` does not catch it. Never swallow it. This coroutine catches it and keeps looping:

```python
async def stubborn():
    while True:
        try:
            await asyncio.sleep(1)
        except asyncio.CancelledError:
            print("ignoring cancel")
```

Running it under `asyncio.timeout(0.1)` prints `ignoring cancel` once and then runs forever: the timeout fired, the cancellation was eaten, and nothing ever raises `TimeoutError`. If you must catch `CancelledError` to clean up, re-raise it with a bare `raise`. `asyncio.shield(aw)` protects an operation that must not be interrupted, such as a commit, from cancellation of the awaiting code—though if the caller itself is cancelled while awaiting it, `CancelledError` is still raised in the caller while `aw` keeps running in the background.

> **Coming from JS/TS.** JavaScript needs an `AbortController` passed explicitly to every function that should be cancellable, and each API has to check the signal. In Python every task is cancellable at every `await`, with no extra parameter; the price is that any `await` can raise `CancelledError`.

### Queues, semaphores and `sleep(0)`

`asyncio.Queue` is the async version of `queue.Queue`, for producer and consumer tasks, with the same `shutdown()` (3.13) and an `asyncio.QueueShutDown` exception:

```python
import asyncio

async def worker(name, queue, done):
    while True:
        try:
            n = await queue.get()
        except asyncio.QueueShutDown:
            return
        await asyncio.sleep(0.01 * n)
        done[name] = done.get(name, 0) + 1

async def main():
    queue = asyncio.Queue(maxsize=3)
    done = {}
    async with asyncio.TaskGroup() as tg:
        for i in range(3):
            tg.create_task(worker(f"w{i}", queue, done))
        for n in range(9):
            await queue.put(n)
        queue.shutdown()
    print(sum(done.values()), "items,", len(done), "workers")

asyncio.run(main())
```

```text
9 items, 3 workers
```

A fixed number of workers reading from a queue bounds concurrency. When you have a list of coroutines instead, `asyncio.Semaphore(n)` does the same: `async with sem:` lets at most `n` tasks past at once, as Chapter 13 showed for HTTP requests. The asyncio module also has `Lock`, `Event`, `Condition` and `Barrier`; they look like their `threading` counterparts but must be awaited, and they protect against interleaving at `await` points, not against threads.

Tasks switch only at `await`. Code between two `await`s runs without interruption, which is why `asyncio` code needs far fewer locks than threaded code. `await asyncio.sleep(0)` yields to the loop without waiting, letting other tasks run: if `step(name)` prints `name, i` and then awaits `sleep(0)` for `i` in `range(2)`, `gather(step("a"), step("b"))` prints `a 0`, `b 0`, `a 1`, `b 1`; without the `sleep(0)` it prints `a 0`, `a 1`, `b 0`, `b 1`. A long CPU loop inside a coroutine can use `sleep(0)` every few thousand iterations to keep the loop responsive, though moving the work to a thread or process is usually better.

### Async iteration and async context managers

An `async def` function containing `yield` is an **async generator**, consumed with `async for` (or an async comprehension). `contextlib.asynccontextmanager` turns an async generator with one `yield` into an async context manager for `async with`, exactly as `contextmanager` does for sync code (Chapter 7):

```python
import asyncio
from contextlib import asynccontextmanager

async def countdown(n):
    while n > 0:
        await asyncio.sleep(0.01)
        yield n
        n -= 1

@asynccontextmanager
async def connection(name):
    print("open", name)
    try:
        yield name.upper()
    finally:
        print("close", name)

async def main():
    async with connection("db") as conn:
        print("using", conn)
        async for n in countdown(3):
            print(n)
    print([n async for n in countdown(4)])

asyncio.run(main())
```

```text
open db
using DB
3
2
1
close db
[4, 3, 2, 1]
```

The protocols behind them are `__aiter__`/`__anext__` and `__aenter__`/`__aexit__`, the async twins of the methods from Chapters 5 and 7. Database sessions, HTTP clients and paginated APIs are typically exposed this way.

> **Coming from JS/TS.** `async def` with `yield` is `async function*`, and `async for` is `for await`. `async with` has no exact JS equivalent; the closest is `await using` with `Symbol.asyncDispose`.

### Blocking the loop, and how to avoid it

The event loop runs one coroutine at a time. A coroutine that calls blocking code (`time.sleep`, `requests.get`, a synchronous database driver, a long computation) blocks every other task until it returns. Python cannot detect this by type; the code runs, just badly. Debug mode (`asyncio.run(main(), debug=True)`, or `PYTHONASYNCIODEBUG=1`) logs every step that holds the loop for more than 100 ms:

```python
import asyncio
import time

async def blocking():
    time.sleep(0.3)             # blocks the whole loop

async def ticker():
    for _ in range(3):
        print("tick", round(time.perf_counter() - T0, 1))
        await asyncio.sleep(0.1)

async def main():
    await asyncio.gather(ticker(), blocking())

T0 = time.perf_counter()
asyncio.run(main(), debug=True)
```

```text
tick 0.0
tick 0.3
tick 0.4
```

The ticker should print every 0.1 seconds, but it waits 0.3 seconds for `time.sleep`. Debug mode also writes to stderr: ``Executing <Task finished name='Task-3' coro=<blocking() ...>> took 0.300 seconds``. Debug mode also reports coroutines that were never awaited with the place they were created, and calls to non-thread-safe loop methods from other threads.

The fix is to move blocking calls off the loop. `asyncio.to_thread(fn, *args)` runs a function in the default thread pool and awaits its result. With this version of `blocking`, the ticks come at 0.0, 0.1 and 0.2 seconds and debug mode has nothing to report:

```python
async def blocking():
    await asyncio.to_thread(time.sleep, 0.3)
```

For CPU-bound work, `loop.run_in_executor` accepts any executor, including a process pool (the function and its arguments must be picklable, as before):

```python
loop = asyncio.get_running_loop()
with ProcessPoolExecutor() as pool:
    total = await loop.run_in_executor(pool, checksum, data)
```

To run many child processes concurrently without blocking the loop (Chapter 12), use `asyncio.create_subprocess_exec`:

```python
proc = await asyncio.create_subprocess_exec(
    "git", "status",
    stdout=asyncio.subprocess.PIPE,
)
out, _ = await proc.communicate()
```

The other direction, calling async code from a synchronous program, is `asyncio.run` at the top. Calling it from inside a running loop is an error; code that already runs on the loop should simply `await`. From another thread, `asyncio.run_coroutine_threadsafe(coro, loop)` submits a coroutine to a loop and returns a `concurrent.futures.Future`.

### Seeing what tasks are doing

Since 3.14, `python -m asyncio ps PID` and `python -m asyncio pstree PID` attach to a running Python process and list its asyncio tasks. `ps` prints a table with each task's name, its coroutine stack (`sleep -> handle`) and what awaits it; `pstree` draws the tree from `Task-1` running `main`, through `TaskGroup.__aexit__`, to each child task and the line it is suspended on. Name your tasks (`create_task(coro, name="handler-0")`) and this becomes a quick way to find a stuck one. It worked on Windows without extra permissions for a process started by the same user.

## Subinterpreters

A **subinterpreter** is a separate Python interpreter inside the same process, with its own modules, its own `__main__` and, since 3.12, its own GIL. Python 3.14 added a public API for them: the `concurrent.interpreters` module and `concurrent.futures.InterpreterPoolExecutor`. Nothing is shared implicitly; you pass data in and out:

```python
from concurrent import interpreters

interp = interpreters.create()
interp.exec("print('hello from', __name__)")
print(interp.call(pow, 2, 10))
q = interpreters.create_queue()
interp.prepare_main(q=q)
interp.exec("q.put(sum(range(10)))")
print(q.get())
interp.close()
```

```text
hello from __main__
1024
45
```

`InterpreterPoolExecutor` has the same API as the other two pools and was the fastest option in the timing table above, on the standard build: parallel like processes, cheaper to start. The constraints resemble processes: functions and arguments must be picklable or shareable, every interpreter imports its modules again, and an extension module works only if it declares support for multiple interpreters, which many third-party ones do not yet do. Treat subinterpreters as promising but young; processes remain the safe choice for CPU-bound work today.

## Choosing a concurrency model

| Workload | Use | Why |
|---|---|---|
| A few blocking calls in a script | `ThreadPoolExecutor` | Least code; works with sync libraries |
| Many concurrent network calls | `asyncio` | Thousands of tasks, cheap switches |
| An async framework (FastAPI) | `asyncio` | The framework already runs a loop |
| Blocking call inside async code | `asyncio.to_thread` | Keeps the loop responsive |
| CPU-bound pure Python | `ProcessPoolExecutor` | One GIL per process |
| CPU-bound, shared big data | Free-threaded build | Threads without copying |
| CPU-bound in NumPy or similar | Threads | The library releases the GIL |
| Isolated CPU work, experiments | Subinterpreters | Cheaper than processes |

Two questions decide most cases. Is the program waiting or computing? Waiting: threads or `asyncio`, and `asyncio` if your libraries are async or you need thousands of concurrent operations. Computing: processes, unless the free-threaded build and your dependencies fit. Don't mix models without a reason; a pool of threads inside each of a pool of processes, each running an event loop, is hard to debug.

## Sharp edges

- **Forgetting `await`**: a coroutine called without `await` never runs; look for the `never awaited` warning.
- **Fire-and-forget tasks** without a stored reference can be garbage-collected mid-flight.
- **Swallowing `CancelledError`**, or catching `BaseException` broadly in async code, breaks timeouts and shutdown.
- **Blocking the event loop** with `time.sleep`, `requests` or heavy computation stalls every task; use debug mode to find it.
- **Shared state without a lock** works by accident under the GIL and fails on the free-threaded build.
- **No `__main__` guard** with process pools fails on Windows and macOS (and with `forkserver` on Linux).
- **Unpicklable arguments** (lambdas, open files, locks) can't go to a process pool; large ones are slow.
- **Daemon threads** are killed mid-operation at exit; non-daemon threads that never finish keep the program alive.
- **Exceptions in plain `Thread`s** are printed and lost; use an executor and check the futures.

## Mental model checklist

- The GIL lets one thread run Python bytecode at a time; it is released during blocking I/O.
- I/O-bound work overlaps with threads or `asyncio`; CPU-bound work needs processes, subinterpreters or the free-threaded build.
- Threads share all objects; read-modify-write sequences need a `Lock`, and `queue.Queue` passes work safely.
- Executors wrap each call in a future that holds the result or the exception.
- Process pools pickle functions, arguments and results, and the main module must be import-safe.
- A coroutine runs only when awaited or wrapped in a task; `asyncio.run` starts the loop.
- Tasks switch only at `await`; anything that blocks between awaits blocks everything.
- `TaskGroup` cancels siblings on failure and raises an `ExceptionGroup`.
- Cancellation is a `CancelledError` raised at an `await`; let it propagate.

## Key takeaways

- Measure with `time.perf_counter()` and decide whether you are waiting or computing before choosing a model.
- Prefer `concurrent.futures` pools to raw threads and processes; collect results and exceptions from futures.
- Protect shared mutable state with locks, or avoid it with queues and pure functions; don't rely on the GIL.
- Use `ProcessPoolExecutor` for CPU-bound Python, reuse the pool, and guard the entry point.
- The free-threaded build makes threads parallel for CPU work, at a cost to single-thread speed and with extension compatibility to check.
- Use `asyncio.run` once, `TaskGroup` for concurrent tasks, `asyncio.timeout` for deadlines and a semaphore or queue to bound concurrency.
- Never block the event loop; push blocking calls to `asyncio.to_thread` and CPU work to a process pool.
- Subinterpreters are a new, promising option; processes remain the default for parallel CPU work.

## Review Questions

1. What does the GIL prevent, and why do threads still speed up programs that download files?
2. What happens to a daemon thread when the main thread finishes? Give one job suitable for a daemon thread and one that is not.
3. What happens to an exception raised inside the target function of a plain `threading.Thread`?
4. Find the bug:

    ```python
    balance = 100
    def withdraw(amount):
        global balance
        if balance >= amount:
            time.sleep(0.01)    # check fraud rules
            balance -= amount
    # two threads call withdraw(80) at the same time
    ```

5. What does this print?

    ```python
    lock = threading.Lock()
    print(lock.acquire(), lock.acquire(timeout=0.1))
    ```

6. When do you need an `RLock` instead of a `Lock`?
7. How do you ask a background thread to stop, given that Python cannot kill threads? Show the loop.
8. What does `queue.Queue.shutdown()` do, and what did code use before it existed?
9. What is the difference between `threading.local` and `contextvars.ContextVar`?
10. What is the difference between `pool.map(fn, items)` and `pool.submit` with `as_completed`, both for ordering and for exceptions?
11. A `Future` holds an exception. What do `f.result()` and `f.exception()` do?
12. Why does mapping a lambda over a `ProcessPoolExecutor` fail when the same code works with a `ThreadPoolExecutor`?
13. What goes wrong on Windows when a script creates a `ProcessPoolExecutor` at module level without the `__main__` guard?
14. What is the default multiprocessing start method on Windows, on macOS and on Linux in 3.15?
15. Why were four processes only about twice as fast as one in this chapter's prime-counting example?
16. How do you check at runtime whether the GIL is enabled, and how can a free-threaded interpreter end up with the GIL enabled anyway?
17. Why did the plain `count += 1` loop lose updates on the free-threaded build but not on the standard build, and what does that tell you about the code?
18. What does this print?

    ```python
    async def f():
        return 42
    x = f()
    print(type(x).__name__)
    ```

19. What does `asyncio.run` do, and why should a program call it only once?
20. Find the bug:

    ```python
    async def handler(request):
        asyncio.create_task(send_welcome_email(request.user))
        return {"status": "ok"}
    ```

21. What does a `TaskGroup` do when one of its tasks raises, and how do you handle the error it raises?
22. Find the bug:

    ```python
    async def worker(queue):
        while True:
            try:
                job = await queue.get()
                await process(job)
            except BaseException:
                log.exception("job failed")
    ```

23. Why does `asyncio` code need fewer locks than threaded code, and when does it still need one?
24. What does this print?

    ```python
    async def job():
        try:
            await asyncio.sleep(1)
            print("done")
        finally:
            print("cleanup")

    async def main():
        try:
            async with asyncio.timeout(0.1):
                await job()
        except TimeoutError:
            print("timeout")

    asyncio.run(main())
    ```

25. An async endpoint calls a synchronous library that takes 2 seconds. What happens to the other requests, and how do you fix it?
26. Name two things `asyncio` debug mode reports.
27. How do subinterpreters differ from threads and from processes?
28. Choose a model and justify it: (a) resize 10 000 images with a pure-Python library; (b) call an API for 5 000 IDs with at most 20 requests in flight; (c) a CLI that runs three slow `subprocess` commands at once.
