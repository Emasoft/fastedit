"""One merge model for the whole machine (issue #112).

Every fastedit process used to load its own copy of the merge model, and an
MCP server kept its copy for as long as it ran. Now the first merge that needs
the model starts one background process. The CLI and all MCP servers send
their merges to it over a private Unix socket.

* One merge at a time. Clients wait in the listen queue of the socket.
* It exits after ``FASTEDIT_MODEL_IDLE_S`` seconds without a merge (300). The
  last merge sets the time.
* A running generation cannot be stopped from inside. A merge, or a load of
  the model, that takes longer than ``FASTEDIT_MODEL_REQUEST_TIMEOUT_S`` (300) gets an error and ends
  the process. Waiting clients see the connection close and start a new one.
* It holds a model slot of :mod:`fastedit.resource_hub` while the model is
  loaded, so it counts in ``max_model_instances``.
* A client whose code or model differs asks it to exit and starts its own.
* It tells a client when its merge starts. If the process ends after that, the
  merge is an error and is not run again anywhere, because it could end the
  next process as well. A merge that was only waiting is sent again.

When it cannot run (Windows, ``FASTEDIT_SHARED_MODEL=0``, or it fails to
start), :class:`SharedEngine` loads the model in the calling process under a
model slot, and unloads it before it gives the slot back. An error while it
unloads gives the slot back too.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import os
import select
import socket
import struct
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .resource_hub import SlotWaitTimeout, acquire_slot, hub_dir, load_limits

try:
    import fcntl
except ImportError:  # pragma: no cover -- Windows
    fcntl = None  # type: ignore[assignment]

_LENGTH = struct.Struct(">I")
_MAX_MESSAGE = 256 * 1024 * 1024
_START_TIMEOUT_S = 60.0  # Python alone can take many seconds on a busy machine.
_START_TRIES = 3
_WAIT_NOTE_S = 5.0
_READ_TIMEOUT_S = 30.0
_ATTEMPTS = 10
# Raise it when the messages change: the code of a client can be older than the
# code of the process it starts.
_PROTOCOL = 1
_MODEL_SUFFIXES = frozenset({".safetensors", ".json", ".jinja", ".model", ".txt"})
_MAX_LOG_BYTES = 1_000_000
# macOS allows 104 bytes for the path of a Unix socket, the final NUL included.
_MAX_SOCKET_PATH = 103
# The code that turns a request into a merge. An update of any of these files
# must not be answered by a process that still runs the old code.
_ENGINE_FILES = (
    "model_server.py", "inference/mlx_engine.py", "inference/merge.py",
    "inference/cache_utils.py", "inference/prefix_cache.py", "inference/mlx_compat.py",
    "data_gen/prompt_templates.py", "data_gen/ast_analyzer.py", "split_join.py",
    "resource_hub.py",
)


class ModelServerUnavailable(RuntimeError):
    """The shared process cannot serve; the caller loads the model itself."""


class ModelRequestError(RuntimeError):
    """The shared process answered a merge with an error."""


def _seconds(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as e:
        raise ValueError(f"{name} must be a number, got {raw!r}") from e
    if value <= 0:
        raise ValueError(f"{name} must be positive, got {raw!r}")
    return value


def _idle_seconds() -> float:
    return _seconds("FASTEDIT_MODEL_IDLE_S", 300.0)


def shared_model_enabled() -> bool:
    """Whether this machine and environment can use the shared process."""
    return (
        os.environ.get("FASTEDIT_SHARED_MODEL", "1").strip() != "0"
        and fcntl is not None
        and hasattr(socket, "AF_UNIX")
    )


def _run_dir() -> Path:
    directory = hub_dir() / "run"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    return directory


def socket_path() -> Path:
    """The socket of the shared process, in a directory only this user can enter.

    The same for every program that uses this hub. It must not depend on how the
    program names the hub, nor on its ``TMPDIR``: only one process can serve,
    and a program that looks elsewhere would never reach it (issue #117).

    A hub with a long path has it in ``/tmp``, which all users share. When another
    user made that folder first, it is refused, and each program loads the model
    itself. Nothing is sent to a folder of somebody else.
    """
    path = _run_dir().resolve() / "model.sock"
    if len(os.fsencode(path)) <= _MAX_SOCKET_PATH:
        return path
    name = hashlib.sha256(os.fsencode(path)).hexdigest()[:16]
    directory = Path("/tmp") / f"fastedit-{os.getuid()}"
    try:
        directory.mkdir(mode=0o700, exist_ok=True)
        status = directory.lstat()
    except OSError as e:
        raise ModelServerUnavailable(f"no folder for its socket: {e}") from e
    if directory.is_symlink() or status.st_uid != os.getuid() or status.st_mode & 0o077:
        raise ModelServerUnavailable(f"{directory} is not private to this user")
    return directory / f"{name}.sock"


def _identity(model_path: str) -> str:
    """Changes when the engine code or the model on disk changes.

    A client reads it for every request and never keeps it: an MCP server that
    runs across an update of fastedit would otherwise disagree with every new
    process, and load its own model for each edit.
    """
    digest = hashlib.sha256()
    package = Path(__file__).parent
    for name in _ENGINE_FILES:
        digest.update((package / name).read_bytes())
    model = Path(model_path)
    digest.update(os.fsencode(model))
    for file in sorted(model.glob("*")) if model.is_dir() else []:
        if file.suffix not in _MODEL_SUFFIXES:
            continue
        status = file.stat()
        digest.update(f"{file.name}:{status.st_size}:{status.st_mtime_ns}".encode())
    return digest.hexdigest()


def _send(connection: socket.socket, message: dict[str, Any]) -> None:
    data = json.dumps(message).encode("utf-8", "surrogatepass")
    connection.sendall(_LENGTH.pack(len(data)) + data)


def _receive(connection: socket.socket) -> dict[str, Any]:
    def exactly(count: int) -> bytes:
        parts = []
        while count:
            part = connection.recv(min(count, 1 << 20))
            if not part:
                raise ConnectionResetError("the connection closed early")
            parts.append(part)
            count -= len(part)
        return b"".join(parts)

    (length,) = _LENGTH.unpack(exactly(_LENGTH.size))
    if length > _MAX_MESSAGE:
        raise ConnectionError(f"a message of {length} bytes is too large")
    try:
        return json.loads(exactly(length).decode("utf-8", "surrogatepass"))
    except ValueError as e:
        raise ConnectionError(f"not a message of the shared model: {e}") from e


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------


def _is_silent(connection: socket.socket, seconds: float) -> bool:
    """Whether nothing arrives on *connection* within *seconds*.

    Not with ``select()``: it refuses descriptors above 1023, and a multi-edit
    holds an open lock file for each of its targets.
    """
    connection.settimeout(seconds)
    try:
        connection.recv(1, socket.MSG_PEEK)
    except (TimeoutError, BlockingIOError):  # The second one for zero seconds.
        return True
    return False


def _client_is_gone(connection: socket.socket) -> bool:
    readable, _, _ = select.select([connection], [], [], 0)
    return bool(readable) and connection.recv(1, socket.MSG_PEEK) == b""


@contextlib.contextmanager
def _time_limit(connection: socket.socket, what: str, limit: float):
    """End the whole process, after telling the client, when the body takes too long."""
    finished = threading.Event()

    def watch() -> None:
        if finished.wait(limit):
            return
        _log(f"{what} stopped after {limit:g}s")
        with contextlib.suppress(OSError):
            _send(connection, {
                "error": f"{what} took longer than {limit:g}s and was stopped "
                         f"(FASTEDIT_MODEL_REQUEST_TIMEOUT_S raises the limit)",
                "type": "timeout",
            })
        os._exit(3)

    threading.Thread(target=watch, daemon=True).start()
    try:
        yield
    finally:
        finished.set()


def _log(text: str) -> None:
    print(
        f"{time.strftime('%Y-%m-%d %H:%M:%S')} pid {os.getpid()} {text}",
        file=sys.stderr, flush=True,
    )


@contextlib.contextmanager
def _logged(what: str):
    """Log the start and the end: a process that dies in between leaves the start."""
    start = time.monotonic()
    _log(f"{what} started")
    try:
        yield
    finally:
        _log(f"{what} ended after {time.monotonic() - start:.1f}s")


def _answer(connection: socket.socket, engine, request: dict[str, Any], limit: float) -> None:
    """Run one merge and send its result, or its error, to the client that asked."""
    with _time_limit(connection, "the merge", limit):
        try:
            result = engine.merge_auto(*request["args"], **request["kwargs"])
            reply = {"result": dataclasses.asdict(result)}
        except Exception as e:  # noqa: BLE001 -- the error belongs to the client that asked
            reply = {"error": str(e) or type(e).__name__, "type": type(e).__name__}
    _send(connection, reply)


def _answer_waiting(listener: socket.socket, reply: dict[str, Any]) -> None:
    """Give every client that is already waiting the same answer."""
    listener.settimeout(0)
    while True:
        try:
            connection, _ = listener.accept()
        except (BlockingIOError, TimeoutError):
            return
        with connection, contextlib.suppress(OSError, ValueError):
            connection.settimeout(_READ_TIMEOUT_S)
            _receive(connection)
            _send(connection, reply)


def serve(model_path: str, build_engine: Callable[[str], Any]) -> int:
    """Answer merges until idle. Returns at once when another process already serves."""
    idle = _idle_seconds()
    identity = _identity(model_path)
    lock = os.open(_run_dir() / "model-server.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(lock)
        _log("exit: another process already serves")
        return 0
    path = socket_path()
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    engine = lease = None
    try:
        # The lock is held, so a socket file here belongs to a dead process.
        path.unlink(missing_ok=True)
        listener.bind(str(path))
        path.chmod(0o600)
        listener.listen(128)
        _log("ready")
        deadline = time.monotonic() + idle
        while True:
            listener.settimeout(max(deadline - time.monotonic(), 0.01))
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                _log(f"exit: idle for {idle:g}s")
                return 0
            with connection:
                connection.settimeout(_READ_TIMEOUT_S)
                try:
                    request = _receive(connection)
                    if request.get("protocol", 0) < _PROTOCOL:
                        # Not "unavailable": this process keeps the model slot, so
                        # the client would wait for it in vain.
                        _send(connection, {
                            "error": "fastedit was updated while this program ran; restart "
                                     "the program to use the merge model again",
                            "type": "protocol",
                        })
                        continue
                    if request.get("protocol") != _PROTOCOL or request.get("identity") != identity:
                        # Not this client's model or code, or a newer client:
                        # make room for its own process.
                        _log("exit: a client has another model or fastedit version")
                        _send(connection, {"replaced": True})
                        return 0
                    if _client_is_gone(connection):
                        continue
                    idle, limit = float(request["idle"]), float(request["limit"])
                    if engine is None:
                        try:
                            lease = acquire_slot("model")
                            with _time_limit(connection, "loading the model", limit), _logged("load"):
                                engine = build_engine(model_path)
                        except SlotWaitTimeout as e:
                            # This client, and those behind it, would only wait for
                            # the same slot again.
                            _log(f"exit: {e}")
                            reply = {"error": str(e), "type": "timeout"}
                            _send(connection, reply)
                            _answer_waiting(listener, reply)
                            return 1
                        except Exception as e:  # noqa: BLE001 -- reported to the client, which falls back
                            _log(f"exit: the model does not load: {e!r}")
                            _send(connection, {"unavailable": str(e) or type(e).__name__})
                            return 1
                    _send(connection, {"started": True})
                    with _logged("merge"):
                        _answer(connection, engine, request, limit)
                except (OSError, ValueError, KeyError):
                    pass  # This client is gone or sent nonsense; the others still wait.
            deadline = time.monotonic() + idle
    finally:
        # Remove the name first: a client that finds no socket starts a new process.
        path.unlink(missing_ok=True)
        listener.close()
        engine = None
        if lease is not None:
            lease.release()
        os.close(lock)


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


def _start_server(model_path: str) -> subprocess.Popen:
    path = _run_dir() / "model-server.log"
    if path.exists() and path.stat().st_size > _MAX_LOG_BYTES:
        with contextlib.suppress(FileNotFoundError):  # Another client was faster.
            path.replace(path.with_name("model-server.log.1"))
    with open(path, "ab") as log:
        return subprocess.Popen(
            [sys.executable, "-m", "fastedit.model_server", model_path],
            stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            start_new_session=True, cwd="/",
        )


def _tell(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _connect(model_path: str, budget: float) -> socket.socket:
    """Connect to the shared process, starting it when there is none.

    ``TimeoutError`` after *budget* seconds, the time this edit has left.
    """
    path = str(socket_path())
    give_up = time.monotonic() + budget
    deadline = time.monotonic() + _START_TIMEOUT_S
    note_at = time.monotonic() + _WAIT_NOTE_S
    server = None
    failed_starts = 0
    while True:
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        # Without a time limit, Linux waits in connect() while the queue is full.
        connection.settimeout(1)
        busy = False
        try:
            connection.connect(path)
            return connection
        except (BlockingIOError, TimeoutError):
            connection.close()
            busy = True
        except FileNotFoundError:
            connection.close()
        except ConnectionRefusedError:
            connection.close()
            # macOS refuses when the queue is full. A process started here
            # then ends with 0, because another one serves.
            busy = server is not None and server.poll() == 0
        except OSError:
            connection.close()
            raise
        if time.monotonic() > give_up:
            raise TimeoutError("no connection to the shared model process")
        if busy:
            deadline = time.monotonic() + _START_TIMEOUT_S
            server = None
            time.sleep(0.5)
        elif server is None or server.poll() is not None:
            if server is not None and server.returncode:
                # One failure can be the merge of another client, which got to
                # the new process first and ended it.
                failed_starts += 1
                if failed_starts == _START_TRIES:
                    raise ModelServerUnavailable(
                        f"the model process ended with exit code {server.returncode}; "
                        f"see {_run_dir() / 'model-server.log'}"
                    )
            server = _start_server(model_path)
        if time.monotonic() > deadline:
            raise ModelServerUnavailable("the model process did not start in time")
        if time.monotonic() > note_at:
            _tell("waiting for the shared model process to start, or to take more edits...")
            note_at = float("inf")  # Once is enough.
        time.sleep(0.05)


def _request(model_path: str, args: tuple, kwargs: dict[str, Any]) -> dict[str, Any]:
    """Send one merge and return the answer.

    ``ModelServerUnavailable`` means that the merge never ran, so the caller
    may run it. Every other failure is a ``ModelRequestError``.
    """
    limit = _seconds("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", 300.0)
    # The process can outlive the client that started it, so every client
    # sends its own settings. The last merge sets the idle time.
    message = {
        "protocol": _PROTOCOL, "identity": _identity(model_path),
        "args": args, "kwargs": kwargs,
        "idle": _idle_seconds(), "limit": limit,
    }
    # For all tries together: a model that hangs on every load must not hold a
    # waiting edit for one time limit after another.
    wait = load_limits().slot_wait_timeout_s + limit
    deadline = time.monotonic() + wait

    def left() -> float:
        return max(deadline - time.monotonic(), 0.01)

    replaced = told = False
    for _attempt in range(_ATTEMPTS):
        started = False
        try:
            with _connect(model_path, left()) as connection:
                connection.settimeout(left())
                _send(connection, message)
                if not told and _is_silent(connection, min(_WAIT_NOTE_S, left())):
                    _tell("waiting for the shared model: it is loading, or busy with another edit...")
                    told = True
                connection.settimeout(left())
                reply = _receive(connection)
                if reply.get("started"):
                    started = True
                    connection.settimeout(limit + _READ_TIMEOUT_S)
                    reply = _receive(connection)
        except TimeoutError as e:
            raise ModelRequestError(f"no answer from the shared model after {wait:g}s") from e
        except OSError as e:
            if started:
                # Run again, here or there, it could end the next process too.
                raise ModelRequestError(
                    f"the shared model process ended while it ran this merge ({e})"
                ) from e
            replaced = False
            continue  # This merge was only waiting; the next try starts a new process.
        if not reply.get("replaced"):
            return reply
        replaced = True
        time.sleep(0.05)
    if replaced:
        raise ModelServerUnavailable("another model or fastedit version keeps taking its place")
    raise ModelRequestError(
        f"the shared model process ended {_ATTEMPTS} times before this merge could run; "
        f"see {_run_dir() / 'model-server.log'}"
    )


class SharedEngine:
    """Stands in for an engine; the model is only reached when a merge needs it."""

    def __init__(self, model_path: str, build_engine: Callable[[str], Any] | None = None):
        # The shared process runs in another directory.
        self._model_path = str(Path(model_path).expanduser().resolve())
        self._build_engine = build_engine or _build_mlx_engine
        self._own_engine: Any = None
        self._lease = None
        self._state = threading.Lock()
        self._merging = self._closed = False

    def merge_auto(self, *args, **kwargs):
        with self._state:
            # The thread of a cancelled MCP call goes on with its next chunk.
            self._refuse_when_closed()
            self._merging = True
        try:
            return self._merge(args, kwargs)
        finally:
            with self._state:
                self._merging = False
                closed = self._closed
            if closed:
                self._unload()

    def _refuse_when_closed(self) -> None:
        if self._closed:
            raise ModelRequestError("this edit has ended, so its merge does not run")

    def _merge(self, args: tuple, kwargs: dict[str, Any]):
        if self._build_engine is _build_mlx_engine and not Path(self._model_path).is_dir():
            raise ModelRequestError(
                f"there is no model folder {self._model_path}; check FASTEDIT_MODEL_PATH or --model-path"
            )
        if self._own_engine is None and shared_model_enabled():
            try:
                return self._merge_shared(args, kwargs)
            except (ModelServerUnavailable, OSError) as e:
                print(
                    f"note: the shared model is not available ({e}); loading it in "
                    f"this process.",
                    file=sys.stderr,
                )
        if self._own_engine is None:
            if self._lease is None:  # Still held when the last load failed.
                # Not reentrant: the last edit on this pool thread can
                # hold its model, until another thread has unloaded it.
                self._lease = acquire_slot("model", reentrant=False, before_retry=self._refuse_when_closed)
            self._refuse_when_closed()  # The wait for the slot can be long.
            self._own_engine = self._build_engine(self._model_path)
        return self._own_engine.merge_auto(*args, **kwargs)

    def _merge_shared(self, args: tuple, kwargs: dict[str, Any]):
        from .inference.merge import MergeResult

        reply = _request(self._model_path, args, kwargs)
        if "unavailable" in reply:
            raise ModelServerUnavailable(reply["unavailable"])
        if "error" in reply:
            error = ValueError if reply["type"] == "ValueError" else ModelRequestError
            raise error(reply["error"])
        return MergeResult(**reply["result"])

    def close(self) -> None:
        """End the edit: unload a model this process loaded, then free the slot.

        A cancelled MCP call closes while its merge still runs in a thread.
        That merge then unloads the model when it ends. No merge starts after
        this, so nothing uses the model while it is unloaded.
        """
        with self._state:
            self._closed = True
            if self._merging:
                return
        self._unload()

    def _unload(self) -> None:
        lease, self._lease = self._lease, None
        try:
            if self._own_engine is not None:
                self._own_engine = None
                _free_model_memory()
        finally:
            # Also after an error, when some memory can still be in use: a slot that
            # is never given back stops every later edit that needs the model.
            if lease is not None:
                lease.release()


def _build_mlx_engine(model_path: str):
    from .inference.mlx_engine import MLXEngine

    return MLXEngine(model_path)


def _free_model_memory() -> None:
    import gc

    gc.collect()
    mlx = sys.modules.get("mlx.core")
    if mlx is not None:
        mlx.clear_cache()


if __name__ == "__main__":
    sys.exit(serve(sys.argv[1], _build_mlx_engine))
