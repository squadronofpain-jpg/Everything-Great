import asyncio
import fcntl
import os
import pty
import struct
import termios
from typing import Callable, Dict, Optional


class PTYSession:
    """Stateful interactive PTY shell session."""

    def __init__(self, session_id: str, shell: str = "/bin/zsh", cwd: Optional[str] = None) -> None:
        self.session_id = session_id
        self.master_fd, slave_fd = pty.openpty()
        self.pid = os.fork()
        if self.pid == 0:
            os.setsid()
            os.dup2(slave_fd, 0)
            os.dup2(slave_fd, 1)
            os.dup2(slave_fd, 2)
            os.close(self.master_fd)
            os.close(slave_fd)
            if cwd and os.path.isdir(cwd):
                os.chdir(cwd)
            env = os.environ.copy()
            env.setdefault("TERM", "xterm-256color")
            os.execvpe(shell, [shell], env)
        os.close(slave_fd)
        flags = fcntl.fcntl(self.master_fd, fcntl.F_GETFL)
        fcntl.fcntl(self.master_fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)
        self.closed = False

    def write(self, data: str) -> None:
        if not self.closed:
            os.write(self.master_fd, data.encode("utf-8", errors="ignore"))

    def resize(self, cols: int, rows: int) -> None:
        if not self.closed:
            winsize = struct.pack("HHHH", max(10, rows), max(20, cols), 0, 0)
            fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ, winsize)

    def read_available(self) -> str:
        if self.closed:
            return ""
        try:
            chunk = os.read(self.master_fd, 4096)
            return chunk.decode("utf-8", errors="replace") if chunk else ""
        except BlockingIOError:
            return ""
        except OSError:
            self.closed = True
            return ""

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            try:
                os.close(self.master_fd)
            except OSError:
                pass


class PTYManager:
    def __init__(self) -> None:
        self.sessions: Dict[str, PTYSession] = {}

    def get_or_create(self, session_id: str, cwd: Optional[str] = None) -> PTYSession:
        sess = self.sessions.get(session_id)
        if sess is None or sess.closed:
            sess = PTYSession(session_id, cwd=cwd)
            self.sessions[session_id] = sess
        return sess

    async def stream_output(
        self,
        session_id: str,
        on_output: Callable[[str, str], asyncio.Future],
        poll_interval: float = 0.05,
    ) -> None:
        sess = self.get_or_create(session_id)
        while not sess.closed:
            data = sess.read_available()
            if data:
                await on_output(session_id, data)
            await asyncio.sleep(poll_interval)
