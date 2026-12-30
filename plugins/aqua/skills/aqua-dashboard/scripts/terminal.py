"""The dashboard's terminals: the user's own shell in the project's folder, on a
real pseudo-terminal, so anything that runs in a terminal runs here. macOS and
Linux. They end with the dashboard. Standard library only."""

import os
import signal
import struct
import subprocess
import sys
import threading
import time
import uuid

TERMS = {}
MOST = 12
KEEP = 400_000  # bytes of output a page that opens the terminal later still gets
# Runs in the child: makes the pseudo-terminal the shell's own, so Ctrl+C and jobs work.
# A dashboard started with `&` ignores Ctrl+C, and what it starts would inherit that.
CLAIM = ("import fcntl,os,signal,sys,termios; fcntl.ioctl(0, termios.TIOCSCTTY, 0); "
         "[signal.signal(s, signal.SIG_DFL) for s in (signal.SIGINT, signal.SIGQUIT)]; os.execvp(sys.argv[1], sys.argv[1:])")


def size(cols, rows):
    return struct.pack("HHHH", max(2, min(int(rows or 24), 500)), max(2, min(int(cols or 80), 1000)), 0, 0)


def environment():
    # A dashboard that Claude Code started has its marks, and `claude` would take
    # itself for a nested one.
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID",
                                                            "CLAUDE_CODE_SSE_PORT", "CLAUDE_CODE_CHILD_SESSION")}
    env.update(TERM="xterm-256color", COLORTERM="truecolor", TERM_PROGRAM="aqua", AQUA_DASHBOARD="1")
    if sys.platform == "darwin" and not (env.get("LANG") or env.get("LC_ALL") or env.get("LC_CTYPE")):
        env["LC_CTYPE"] = "UTF-8"
    return env


def start(path, cols=80, rows=24):
    try:
        import fcntl
        import pty
        import termios
    except ImportError:
        raise ValueError("the terminal works on macOS and Linux only")
    if len(TERMS) >= MOST:
        raise ValueError("%d terminals are open; close one first" % MOST)
    shell = os.environ.get("SHELL") or "/bin/sh"
    if not os.access(shell, os.X_OK):
        shell = "/bin/sh"
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, size(cols, rows))
        proc = subprocess.Popen([sys.executable, "-I", "-c", CLAIM, shell] + (["-l"] if sys.platform == "darwin" else []),
                                cwd=path, env=environment(), stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
    except (OSError, ValueError):
        os.close(master)
        raise
    finally:
        os.close(slave)
    term = {"id": uuid.uuid4().hex[:12], "path": path, "name": os.path.basename(shell), "proc": proc, "fd": master,
            "out": bytearray(), "gone": 0, "ended": False, "news": threading.Condition(), "typing": threading.Lock()}
    TERMS[term["id"]] = term
    threading.Thread(target=pump, args=(term,), daemon=True).start()
    return term


def pump(term):
    while True:
        try:
            data = os.read(term["fd"], 65536)
        except OSError:  # Linux says so when the shell is gone
            data = b""
        with term["news"]:
            term["out"] += data
            extra = len(term["out"]) - KEEP
            if extra > 0:
                del term["out"][:extra]
                term["gone"] += extra
            if not data:
                term["ended"] = True
            term["news"].notify_all()
        if not data:
            break
    TERMS.pop(term["id"], None)
    with term["typing"]:
        os.close(term["fd"])
    end(term)


def find(tid):
    term = TERMS.get(tid)
    if not term or term["ended"]:
        raise ValueError("this terminal has ended")
    return term


def type_in(tid, text):
    import select
    term, data = find(tid), text.encode("utf-8", "replace")
    with term["typing"]:
        while data and not term["ended"]:
            if not select.select([], [term["fd"]], [], 5)[1]:
                raise ValueError("the program in the terminal does not take input")
            data = data[os.write(term["fd"], data[:1024]):]


def resize(tid, cols, rows):
    import fcntl
    import termios
    term = find(tid)
    with term["typing"]:
        if not term["ended"]:
            fcntl.ioctl(term["fd"], termios.TIOCSWINSZ, size(cols, rows))


def end(term):
    """The shell and what it runs get the signal a closed window sends."""
    proc = term["proc"]
    try:
        os.killpg(proc.pid, signal.SIGHUP)
    except OSError:
        pass
    try:
        proc.wait(2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def output(term, at):
    """Pieces of what the terminal printed from byte `at` on: (bytes, the
    position after them). (None, position) after a quiet while."""
    while True:
        with term["news"]:
            if at >= term["gone"] + len(term["out"]) and not term["ended"]:
                term["news"].wait(10)
            at = max(at, term["gone"])
            data = bytes(term["out"][at - term["gone"]:])
            ended = term["ended"]
        if data:
            at += len(data)
            yield data, at
            time.sleep(0.01)  # a flood goes out in larger pieces
        elif ended:
            return
        else:
            yield None, at


def listed(path):
    return [{"id": t["id"], "name": t["name"]} for t in TERMS.values() if t["path"] == path and not t["ended"]]
