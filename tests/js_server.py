"""Persistent node process per jsdom harness, shared by the JS DOM tests.

Starting ``node`` and jsdom costs about one second; the 180 jsdom tests used to pay it each.
``JsHarnessServer`` starts ``tests/fixtures/js_serve.js`` once per harness and sends it one
scenario per call, so a harness is loaded once per pytest session.
"""

import atexit
import json
import select
import subprocess
from pathlib import Path
from typing import Any

_SERVE_SCRIPT = Path(__file__).parent / "fixtures" / "js_serve.js"
_REPLY_TIMEOUT_S = 15.0


class JsHarnessServer:
    """One long-lived ``node js_serve.js <harness>`` process, started on first use."""

    def __init__(self, harness: Path, node: str = "node") -> None:
        self._harness = harness
        self._node = node
        self._proc: subprocess.Popen[bytes] | None = None

    def _start(self) -> subprocess.Popen[bytes]:
        proc = subprocess.Popen(
            [self._node, str(_SERVE_SCRIPT), str(self._harness)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        self._proc = proc
        return proc

    def close(self) -> None:
        """Stop the node process (idempotent)."""
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()

    def run(self, scenario: Any) -> Any:
        """Run one scenario through the harness and return its decoded JSON output.

        Args:
            scenario: JSON-serialisable scenario, passed to the harness as process.argv[2].

        Returns:
            The JSON value the harness wrote to stdout.

        Raises:
            AssertionError: the harness failed, crashed or did not answer in time.
        """
        proc = self._proc if self._proc is not None and self._proc.poll() is None else self._start()
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write((json.dumps(scenario) + "\n").encode())
        proc.stdin.flush()
        ready, _, _ = select.select([proc.stdout], [], [], _REPLY_TIMEOUT_S)
        if not ready:
            self.close()
            raise AssertionError(f"Harness {self._harness.name} gave no answer in {_REPLY_TIMEOUT_S}s")
        line = proc.stdout.readline()
        if not line:
            self.close()
            raise AssertionError(f"Harness {self._harness.name} exited unexpectedly")
        reply = json.loads(line)
        assert reply["ok"], f"Harness error:\n{reply['error']}"
        return json.loads(reply["out"])


_SERVERS: dict[Path, JsHarnessServer] = {}


def get_server(harness: Path, node: str = "node") -> JsHarnessServer:
    """Return the shared server for a harness, creating it on first call."""
    if harness not in _SERVERS:
        _SERVERS[harness] = JsHarnessServer(harness, node)
    return _SERVERS[harness]


@atexit.register
def _close_all() -> None:
    for server in _SERVERS.values():
        server.close()
