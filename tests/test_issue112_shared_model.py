"""Issue 112: one merge model for the whole machine. No real model is loaded."""
import ast
import contextlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

from fastedit import model_server
from fastedit.inference.merge import MergeResult
from fastedit.model_server import ModelRequestError, SharedEngine
from fastedit.resource_hub import acquire_slot

pytestmark = pytest.mark.skipif(
    not hasattr(os, "getuid"), reason="the shared process needs Unix sockets",
)

# Logs every load and every merge, so a test can count models and see overlaps.
FAKE_SERVER = textwrap.dedent('''
    import os, sys, time
    from fastedit.inference.merge import MergeResult
    from fastedit.model_server import serve
    log = os.environ["FAKE_LOG"]
    def note(text):
        with open(log, "a") as f:
            f.write(f"{text} {os.getpid()}\\n")
    class Engine:
        def __init__(self, path):
            if os.environ.get("FAKE_LOAD_ERROR"):
                raise RuntimeError("no such model")
            note("load")
            if os.path.exists(log + ".hang"):
                time.sleep(60)
        def merge_auto(self, original, snippet, language=None):
            note("start")
            if snippet == "hang":
                time.sleep(60)
            if snippet == "crash":
                os._exit(9)
            if snippet == "bad":
                raise ValueError("bad snippet")
            time.sleep(0.05)
            note("end")
            return MergeResult(original + snippet + str(language), True, 1, 1.0, 1.0)
    sys.exit(serve(sys.argv[1], Engine))
''')


# Replaces the engine module in a process that runs the real server module.
STUB_ENGINE = textwrap.dedent('''
    import os, sys, types
    from fastedit.inference.merge import MergeResult
    class MLXEngine:
        def __init__(self, path):
            with open(os.environ["FAKE_LOG"], "a") as f:
                f.write(f"load {path}\\n")
        def merge_auto(self, original, snippet, language=None):
            return MergeResult(original + snippet, True, 1, 1.0, 1.0)
    module = types.ModuleType("fastedit.inference.mlx_engine")
    module.MLXEngine = MLXEngine
    sys.modules[module.__name__] = module
''')


class OwnEngine:
    built = 0

    def __init__(self, _path):
        type(self).built += 1

    def merge_auto(self, original, _snippet, _language=None):
        return MergeResult(original + "own", True, 1, 1.0, 1.0)


@pytest.fixture
def shared(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_SHARED_MODEL", "1")
    monkeypatch.setenv("FASTEDIT_HUB_DIR", str(tmp_path / "hub"))
    monkeypatch.setenv("FASTEDIT_MODEL_IDLE_S", "20")
    monkeypatch.setenv("FASTEDIT_MAX_MODEL_INSTANCES", "1")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "10")
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log"))
    script = tmp_path / "server.py"
    script.write_text(FAKE_SERVER)
    processes = []

    def start(model_path):
        process = subprocess.Popen([sys.executable, str(script), model_path])
        processes.append(process)
        return process

    monkeypatch.setattr(model_server, "_start_server", start)
    OwnEngine.built = 0
    yield tmp_path / "log"
    for process in processes:
        with contextlib.suppress(ProcessLookupError):
            process.send_signal(signal.SIGKILL)
        process.wait()


def _engine(model="model-a"):
    return SharedEngine(model, OwnEngine)


def _events(log, kind):
    if not log.exists():
        return []  # No process got as far as loading the model.
    return [line for line in log.read_text().splitlines() if line.startswith(kind)]


def test_many_clients_share_one_model_and_run_one_at_a_time(shared):
    results = {}

    def client(i):
        results[i] = _engine().merge_auto(f"file {i} ", f"snippet {i} ", language="python")

    threads = [threading.Thread(target=client, args=(i,)) for i in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert {i: r.merged_code for i, r in results.items()} == {
        i: f"file {i} snippet {i} python" for i in range(12)
    }
    assert len(_events(shared, "load")) == 1
    order = [line.split()[0] for line in shared.read_text().splitlines()[1:]]
    assert order == ["start", "end"] * 12
    assert OwnEngine.built == 0


def test_the_process_exits_when_idle_and_a_new_one_starts(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_MODEL_IDLE_S", "0.5")
    _engine().merge_auto("a", "b")
    deadline = time.monotonic() + ENOUGH_TIME
    while model_server.socket_path().exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not model_server.socket_path().exists()
    acquire_slot("model").release()  # The slot is free again.
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    assert len(_events(shared, "load")) == 2


def test_another_model_replaces_the_process(shared):
    _engine("model-a").merge_auto("a", "b")
    _engine("model-b").merge_auto("a", "b")
    loads = _events(shared, "load")
    assert len(loads) == 2
    assert loads[0] != loads[1]


def test_an_error_reaches_only_the_client_that_caused_it(shared):
    with pytest.raises(ValueError, match="bad snippet"):
        _engine().merge_auto("a", "bad")
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    assert len(_events(shared, "load")) == 1


def test_a_stuck_merge_is_stopped_and_the_next_client_is_served(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "1")
    _engine().merge_auto("a", "b")
    failed = []

    def stuck():
        try:
            _engine().merge_auto("a", "hang")
        except ModelRequestError as e:
            failed.append(str(e))

    thread = threading.Thread(target=stuck)
    thread.start()
    while thread.is_alive() and len(_events(shared, "start")) < 2:
        time.sleep(0.02)
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    thread.join()
    assert len(failed) == 1
    assert "took longer than 1s" in failed[0]


def test_a_merge_that_kills_the_process_runs_once_and_never_here(shared):
    with pytest.raises(ModelRequestError, match="ended while it ran this merge"):
        _engine().merge_auto("a", "crash")
    assert len(_events(shared, "start")) == 1
    assert OwnEngine.built == 0
    assert _engine().merge_auto("a", "b").merged_code == "abNone"


def test_merges_waiting_behind_crashing_ones_still_get_their_answer(shared):
    _engine().merge_auto("a", "b")
    answers = {}

    def client(i, snippet):
        try:
            answers[i] = _engine().merge_auto(str(i), snippet).merged_code
        except ModelRequestError:
            answers[i] = "error"

    threads = [
        threading.Thread(target=client, args=(i, "crash" if i % 3 == 0 else "!"))
        for i in range(9)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert answers == {i: "error" if i % 3 == 0 else f"{i}!None" for i in range(9)}
    assert OwnEngine.built == 0


@pytest.mark.parametrize("error", [ConnectionResetError("reset"), OSError("other")])
def test_any_socket_error_after_the_start_is_final(shared, monkeypatch, error):
    replies = iter([{"started": True}, error])

    def receive(_connection):
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(model_server, "_receive", receive)
    with pytest.raises(ModelRequestError, match="ended while it ran"):
        _engine().merge_auto("a", "b")
    assert OwnEngine.built == 0


def test_an_http_backend_does_not_wait_for_the_shared_model(shared, monkeypatch, capsys):
    from fastedit import cli

    class Http:
        def merge_auto(self, *_args, **_kwargs):
            raise ModelRequestError("reached the HTTP backend")

    _engine().merge_auto("a", "b")  # The shared process holds the only slot now.
    monkeypatch.setattr(cli, "_make_backend_with_overrides", lambda _args: ("vllm", Http()))
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "0.1")
    with pytest.raises(SystemExit), cli._model_merge_window(None) as merge_fn:
        merge_fn("a", "b")
    assert "reached the HTTP backend" in capsys.readouterr().err


def test_a_model_that_does_not_load_falls_back_to_this_process(shared, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_LOAD_ERROR", "1")
    engine = _engine()
    assert engine.merge_auto("a", "b").merged_code == "aown"
    assert "no such model" in capsys.readouterr().err
    engine.close()
    acquire_slot("model").release()


def test_switched_off_it_loads_here_and_gives_the_slot_back(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_SHARED_MODEL", "0")
    engine = _engine()
    engine.merge_auto("a", "b")
    engine.merge_auto("a", "b")
    assert OwnEngine.built == 1
    engine.close()
    acquire_slot("model").release()
    assert not shared.exists()


def test_the_socket_is_private(shared):
    _engine().merge_auto("a", "b")
    path = model_server.socket_path()
    assert path.stat().st_mode & 0o077 == 0
    assert path.parent.stat().st_mode & 0o077 == 0


def test_separate_processes_start_the_real_module_once(tmp_path, monkeypatch):
    """The real start command, with a stand-in for the engine module only."""
    (tmp_path / "model").mkdir()
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "sitecustomize.py").write_text(STUB_ENGINE)
    package = os.path.dirname(os.path.dirname(model_server.__file__))
    env = {
        **os.environ, "PYTHONPATH": f"{stub}{os.pathsep}{package}",
        "FASTEDIT_HUB_DIR": str(tmp_path / "hub"), "FASTEDIT_SHARED_MODEL": "1",
        "FASTEDIT_MODEL_IDLE_S": "3", "FAKE_LOG": str(tmp_path / "log"),
    }
    code = (
        "import sys; from fastedit.model_server import SharedEngine;"
        "print(SharedEngine('model').merge_auto(sys.argv[1], '!').merged_code)"
    )
    clients = [
        subprocess.Popen(
            [sys.executable, "-c", code, str(i)], cwd=tmp_path, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        for i in range(6)
    ]
    answers = [client.communicate(timeout=ENOUGH_TIME) for client in clients]
    assert [out for out, _err in answers] == [f"{i}!\n" for i in range(6)], answers
    assert (tmp_path / "log").read_text() == f"load {(tmp_path / 'model').resolve()}\n"
    monkeypatch.setenv("FASTEDIT_HUB_DIR", str(tmp_path / "hub"))
    deadline = time.monotonic() + ENOUGH_TIME
    while model_server.socket_path().exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not model_server.socket_path().exists()


def _uses_shared_model(monkeypatch):
    seen = []

    def request(_model_path, args, kwargs):
        # The process that holds the model needs the only slot.
        free = []
        waiter = threading.Thread(target=lambda: free.append(acquire_slot("model").release()))
        waiter.start()
        waiter.join(3)
        assert free, "the command holds the model slot while it waits for the shared model"
        seen.append(args or kwargs)
        return {"error": "stand-in answer", "type": "timeout"}

    monkeypatch.setattr(model_server, "_request", request)
    return seen


@pytest.mark.parametrize("command", ["edit", "batch-edit", "multi-edit"])
def test_cli_commands_go_to_the_shared_model_and_hold_no_slot(
    shared, tmp_path, monkeypatch, capsys, command,
):
    from fastedit import cli

    path = tmp_path / "a.txt"
    path.write_text("one\ntwo\nthree\n")
    snippet = "one\n2\n3\n4\nthree\n"
    arguments = {
        "edit": [str(path), "--snippet", snippet],
        "batch-edit": [str(path), "--edits", json.dumps([{"snippet": snippet}])],
        "multi-edit": ["--file-edits", json.dumps(
            [{"file_path": str(path), "edits": [{"snippet": snippet}]}],
        )],
    }[command]
    seen = _uses_shared_model(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["fastedit", command, *arguments, "--model-path", str(tmp_path)])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 1
    assert seen, capsys.readouterr()
    assert path.read_text() == "one\ntwo\nthree\n"


def test_the_mcp_pool_reaches_the_shared_model_only_for_a_merge(shared, tmp_path):
    import asyncio

    from fastedit.mcp.server import ModelPool

    folder = tmp_path / "model-a"
    folder.mkdir()
    pool = ModelPool(str(folder), size=3)

    async def scenario():
        async with pool.acquire():
            pass
        assert not shared.exists()
        async with pool.acquire() as one, pool.acquire() as two:
            return await asyncio.gather(
                asyncio.to_thread(one.merge_auto, "a", "1"),
                asyncio.to_thread(two.merge_auto, "a", "2"),
            )

    results = asyncio.run(scenario())
    assert [r.merged_code for r in results] == ["a1None", "a2None"]
    assert len(_events(shared, "load")) == 1


def test_a_model_that_hangs_while_loading_is_stopped(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "1")
    hang = shared.with_name(shared.name + ".hang")
    hang.touch()
    with pytest.raises(ModelRequestError, match="loading the model took longer than 1s"):
        _engine().merge_auto("a", "b")
    hang.unlink()
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    assert OwnEngine.built == 0


def test_a_later_client_sets_its_own_idle_time(shared, monkeypatch):
    _engine().merge_auto("a", "b")  # Started with 20 idle seconds.
    monkeypatch.setenv("FASTEDIT_MODEL_IDLE_S", "0.5")
    _engine().merge_auto("a", "b")
    deadline = time.monotonic() + ENOUGH_TIME
    while model_server.socket_path().exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not model_server.socket_path().exists()


def test_edits_waiting_for_a_model_that_never_loads_fail_once(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "2")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "6")
    shared.with_name(shared.name + ".hang").touch()
    outcomes = _merge_at_once(8)
    assert outcomes == ["ModelRequestError"] * 8
    assert OwnEngine.built == 0
    # Eight seconds for all tries of an edit, two for each load. Without the
    # common deadline every edit gets a load of its own.
    assert 1 <= len(_events(shared, "load")) < 7


def _merge_at_once(count):
    """What each of *count* merges at the same time ends with."""
    outcomes = []

    def client():
        try:
            outcomes.append(_engine().merge_auto("a", "b").merged_code)
        except Exception as e:  # noqa: BLE001 -- the outcome is the result of the test
            outcomes.append(type(e).__name__)

    threads = [threading.Thread(target=client) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return outcomes


def _real_server(tmp_path, monkeypatch, engine):
    """Settings for the real start function, with *engine* in place of the model."""
    stub = tmp_path / "stub"
    stub.mkdir()
    (stub / "sitecustomize.py").write_text(engine)
    package = os.path.dirname(os.path.dirname(model_server.__file__))
    for name, value in {
        "PYTHONPATH": f"{stub}{os.pathsep}{package}",
        "FASTEDIT_HUB_DIR": str(tmp_path / "hub"),
        "FASTEDIT_SHARED_MODEL": "1",
        "FASTEDIT_MODEL_IDLE_S": "1",
        "FASTEDIT_MODEL_REQUEST_TIMEOUT_S": "1",
        "FAKE_LOG": str(tmp_path / "log"),
    }.items():
        monkeypatch.setenv(name, value)


def _log_text(tmp_path):
    return (tmp_path / "hub" / "run" / "model-server.log").read_text()


def test_the_log_shows_what_a_stopped_process_was_doing(tmp_path, monkeypatch):
    slow = STUB_ENGINE.replace("return MergeResult", "import time; time.sleep(60); return MergeResult")
    (tmp_path / "model").mkdir()
    _real_server(tmp_path, monkeypatch, slow)
    for _ in range(2):
        with pytest.raises(ModelRequestError, match="the merge took longer"):
            SharedEngine(str(tmp_path / "model")).merge_auto("a", "b")
    log = _log_text(tmp_path)
    assert log.count("load ended after") == 2  # The second start kept the first log.
    assert log.count("merge started") == 2
    assert log.count("the merge stopped after 1s") == 2


def test_a_large_log_is_set_aside(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_HUB_DIR", str(tmp_path / "hub"))
    monkeypatch.setattr(model_server, "_MAX_LOG_BYTES", 10)
    monkeypatch.setattr(model_server.subprocess, "Popen", lambda *_a, **_k: None)
    path = model_server._run_dir() / "model-server.log"
    path.write_text("x" * 11)
    model_server._start_server("model")
    assert path.read_text() == ""
    assert path.with_name("model-server.log.1").read_text() == "x" * 11


def test_a_client_that_runs_across_an_update_keeps_sharing(tmp_path, monkeypatch):
    package = tmp_path / "package"
    shutil.copytree(
        os.path.dirname(model_server.__file__), package / "fastedit",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (tmp_path / "model").mkdir()
    _real_server(tmp_path, monkeypatch, STUB_ENGINE)
    monkeypatch.setenv("PYTHONPATH", f"{tmp_path / 'stub'}{os.pathsep}{package}")
    monkeypatch.setenv("FASTEDIT_MODEL_IDLE_S", "5")
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "30")
    code = (
        "import sys\nfrom fastedit.model_server import SharedEngine\n"
        "for line in sys.stdin:\n"
        "    print(SharedEngine(sys.argv[1]).merge_auto(line.strip(), '!').merged_code, flush=True)\n"
    )
    client = subprocess.Popen(
        [sys.executable, "-c", code, str(tmp_path / "model")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )

    def edit(text):
        client.stdin.write(text + "\n")
        client.stdin.flush()
        return client.stdout.readline()

    try:
        assert edit("a") == "a!\n"
        engine_file = package / "fastedit" / "inference" / "merge.py"
        engine_file.write_text(engine_file.read_text() + "\n# updated\n")
        assert [edit(text) for text in "bcd"] == ["b!\n", "c!\n", "d!\n"]
    finally:
        _out, err = client.communicate()
    assert "not available" not in err
    # One process before the update and one after it.
    assert (tmp_path / "log").read_text().count("load ") == 2
    log = _log_text(tmp_path)
    assert log.count("exit: a client has another model or fastedit version") == 1


@pytest.mark.parametrize("other_version", [False, True])
def test_a_client_with_older_messages_is_told_to_restart(shared, monkeypatch, other_version):
    _engine().merge_auto("a", "b")  # The process holds the only slot now.
    monkeypatch.setattr(model_server, "_PROTOCOL", 0)
    if other_version:
        monkeypatch.setattr(model_server, "_identity", lambda _model_path: "older")
    with pytest.raises(ModelRequestError, match="restart the program"):
        _engine().merge_auto("a", "b")
    assert OwnEngine.built == 0
    monkeypatch.undo()
    assert len(_events(shared, "load")) == 1  # The others keep their process.


def test_a_process_ended_by_another_client_is_not_a_failed_start(shared, monkeypatch):
    start = model_server._start_server
    ended = []

    def first_ends_at_once(model_path):
        if ended:
            return start(model_path)
        ended.append(subprocess.Popen([sys.executable, "-c", "raise SystemExit(9)"]))
        return ended[0]

    monkeypatch.setattr(model_server, "_start_server", first_ends_at_once)
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    assert OwnEngine.built == 0


def test_a_process_that_never_starts_falls_back(shared, monkeypatch, capsys):
    def never(_model_path):
        return subprocess.Popen([sys.executable, "-c", "raise SystemExit(7)"])

    monkeypatch.setattr(model_server, "_start_server", never)
    engine = _engine()
    assert engine.merge_auto("a", "b").merged_code == "aown"
    engine.close()
    assert "ended with exit code 7" in capsys.readouterr().err


def test_no_free_slot_is_one_error_and_not_a_second_wait(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "1")
    slot = acquire_slot("model")
    try:
        with pytest.raises(ModelRequestError, match="queued too long for a model slot"):
            _engine().merge_auto("a", "b")
    finally:
        slot.release()
    assert OwnEngine.built == 0


def test_a_slow_start_is_still_shared(shared, monkeypatch):
    code = "import os, sys, time; time.sleep(3); os.execv(sys.executable, sys.argv[1:])"

    def slowly(model_path):
        server = [sys.executable, str(shared.with_name("server.py")), model_path]
        started.append(subprocess.Popen([sys.executable, "-c", code, *server]))
        return started[-1]

    started = []
    monkeypatch.setattr(model_server, "_start_server", slowly)
    try:
        assert _merge_at_once(3) == ["abNone"] * 3
        assert len(_events(shared, "load")) == 1
        assert OwnEngine.built == 0
    finally:
        for process in started:
            process.kill()
            process.wait()


def test_edits_queued_behind_a_missing_slot_fail_with_the_first(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "4")
    slot = acquire_slot("model")
    sent = []
    send = model_server._send
    monkeypatch.setattr(
        model_server, "_send", lambda *message: (sent.append(message), send(*message)),
    )
    try:
        assert _merge_at_once(4) == ["ModelRequestError"] * 4
    finally:
        slot.release()
    # Each edit is sent once: it does not wait for the same slot again.
    assert len(sent) == 4
    assert OwnEngine.built == 0


def test_a_long_wait_for_the_start_is_announced(shared, monkeypatch, capsys):
    monkeypatch.setattr(model_server, "_WAIT_NOTE_S", 0.0)
    _engine().merge_auto("a", "b")
    assert capsys.readouterr().err.count("waiting for the shared model process to start") == 1


def test_a_newer_client_replaces_an_older_process(shared, monkeypatch):
    """After an update the old process still runs, and must make room by itself."""
    _engine().merge_auto("a", "b")
    server = shared.with_name("server.py")
    server.write_text("from fastedit import model_server\nmodel_server._PROTOCOL = 2\n" + server.read_text())
    monkeypatch.setattr(model_server, "_PROTOCOL", 2)
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    assert len(_events(shared, "load")) == 2
    assert OwnEngine.built == 0


def test_an_edit_says_that_it_waits_for_another_one(shared, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "3")
    monkeypatch.setattr(model_server, "_WAIT_NOTE_S", 0.5)
    _engine().merge_auto("a", "b")
    capsys.readouterr()

    def stuck():
        with contextlib.suppress(ModelRequestError):
            _engine().merge_auto("a", "hang")

    thread = threading.Thread(target=stuck)
    thread.start()
    while thread.is_alive() and len(_events(shared, "start")) < 2:
        time.sleep(0.02)
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    thread.join()
    assert "busy with another edit" in capsys.readouterr().err


def test_a_broken_answer_is_not_taken_for_a_bad_snippet():
    one, two = socket.socketpair()
    with one, two:
        one.sendall(model_server._LENGTH.pack(3) + b"{x}")
        with pytest.raises(ConnectionError, match="not a message"):
            model_server._receive(two)


def test_waiting_works_with_more_than_1024_open_files():
    """A multi-edit holds an open lock file for each of its targets."""
    import fcntl  # Not on Windows, where this file is only skipped.
    import resource

    limits = resource.getrlimit(resource.RLIMIT_NOFILE)
    if limits[1] not in (-1, resource.RLIM_INFINITY) and limits[1] < 1200:
        pytest.skip("this system allows fewer open files")
    resource.setrlimit(resource.RLIMIT_NOFILE, (max(limits[0], 1200), limits[1]))
    one, two = socket.socketpair()
    try:
        with one, two, socket.socket(fileno=fcntl.fcntl(two, fcntl.F_DUPFD, 1100)) as high:
            assert model_server._is_silent(high, 0.05)
            assert model_server._is_silent(high, 0)
            model_server._send(one, {"type": "result"})
            assert not model_server._is_silent(high, 5)
            assert model_server._receive(high) == {"type": "result"}
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, limits)


def test_the_notice_does_not_extend_the_time_limit(shared, monkeypatch):
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "1")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "1")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as silent:
        silent.bind(str(model_server.socket_path()))
        silent.listen()
        started = time.monotonic()
        with pytest.raises(ModelRequestError, match="no answer"):
            _engine().merge_auto("a", "b")
    # Two seconds, less than the five after which an edit says that it waits.
    assert time.monotonic() - started < 4


@pytest.mark.parametrize("answer", [BlockingIOError, TimeoutError])
def test_a_full_queue_ends_with_the_time_limit(shared, monkeypatch, answer):
    """As on Linux, where a full queue does not refuse a connection."""
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "1")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "1")

    tries = []

    class Full(socket.socket):
        def connect(self, _path):
            tries.append(1)
            if len(tries) > 30:
                pytest.fail("the time limit of two seconds does not end the wait")
            assert self.gettimeout()  # Without one, Linux waits here.
            raise answer

    monkeypatch.setattr(model_server.socket, "socket", Full)
    monkeypatch.setattr(model_server, "_start_server", lambda _path: pytest.fail("one is running"))
    with pytest.raises(ModelRequestError, match="no answer"):
        _engine().merge_auto("a", "b")
    assert OwnEngine.built == 0


def test_a_queue_that_refuses_is_waited_for(shared, monkeypatch):
    """As on macOS: the process started here ends, because another one serves."""
    _engine().merge_auto("a", "b")
    monkeypatch.setattr(model_server, "_START_TIMEOUT_S", 2)
    until = time.monotonic() + 4

    class Refusing(socket.socket):
        def connect(self, path):
            if time.monotonic() < until:
                raise ConnectionRefusedError
            super().connect(path)

    monkeypatch.setattr(model_server.socket, "socket", Refusing)
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    monkeypatch.setattr(model_server, "_start_server", lambda _path: ended)
    assert _engine().merge_auto("a", "b").merged_code == "abNone"
    assert OwnEngine.built == 0


def test_a_process_that_cannot_be_reached_is_not_waited_for(shared, monkeypatch):
    """It holds the lock, but its socket is not where this client looks."""
    monkeypatch.setenv("FASTEDIT_MODEL_REQUEST_TIMEOUT_S", "10")
    monkeypatch.setattr(model_server, "_START_TIMEOUT_S", 1)
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    monkeypatch.setattr(model_server, "_start_server", lambda _path: ended)
    engine = _engine()
    assert engine.merge_auto("a", "b").merged_code == "aown"
    engine.close()


def test_the_identity_covers_all_code_the_engine_imports():
    """Read from the source, so that imports inside functions count as well."""
    package = Path(model_server.__file__).parent
    todo, used = ["model_server.py", "inference/mlx_engine.py"], set()
    while todo:
        name = todo.pop()
        if name in used:
            continue
        used.add(name)
        for node in ast.walk(ast.parse((package / name).read_text(encoding="utf-8"))):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module]
            assert not [n for n in names if n.split(".")[0] == "fastedit"], "not followed here"
            if isinstance(node, ast.ImportFrom) and node.level:
                base = (package / name).parents[node.level - 1].joinpath(*(node.module or "").split("."))
                files = [base.with_suffix(".py"), *(base / f"{alias.name}.py" for alias in node.names)]
                todo += [file.relative_to(package).as_posix() for file in files if file.exists()]
    assert used == set(model_server._ENGINE_FILES)
