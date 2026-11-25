import shutil
import subprocess
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def stay_awake() -> Iterator[None]:
    """Blocks suspend (idle, sleep and lid close) while delivering, like `claude-awake`.
    The lock is held by a child process and released when it is terminated."""
    if shutil.which("systemd-inhibit") is None:
        _warn("systemd-inhibit not found, the machine may go to sleep while delivering")
        yield
        return

    lock = subprocess.Popen(
        [
            "systemd-inhibit",
            "--what=idle:sleep:handle-lid-switch",
            "--who=git-deliver",
            "--why=Delivering a branch",
            "--mode=block",
            "sleep", "infinity",
        ],
        stderr=subprocess.PIPE,
        text=True,
    )
    released = threading.Event()

    def warn_if_lost() -> None:
        # systemd-inhibit only exits on its own if it could not take the lock. Watched on the side, so
        # delivering doesn't wait for it to take the lock.
        lock.wait()
        if not released.is_set():
            _warn(f"could not block sleep: {lock.stderr.read().strip() if lock.stderr else lock.returncode}")

    threading.Thread(target=warn_if_lost, daemon=True).start()
    try:
        yield
    finally:
        released.set()
        lock.terminate()
        lock.wait()


def _warn(message: str) -> None:
    print(f"deliver: warning: {message}", file=sys.stderr)
