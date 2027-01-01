"""Run a real loopback-only Waitress process against a disposable database."""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as directory:
        # Use a free local port; no internet exposure or real database.
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = {name: value for name, value in os.environ.items()
               if not name.startswith("STUDYTRACK_")}
        env.update(STUDYTRACK_ENV="development",
                   STUDYTRACK_DB_PATH=str(Path(directory) / "smoke.db"),
                   PORT=str(port))
        log_path = Path(directory) / "server.log"
        base = f"http://127.0.0.1:{port}"
        with log_path.open("wb") as log:
            proc = subprocess.Popen([sys.executable, "serve.py"], cwd=root,
                                    env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 15
                while True:
                    if proc.poll() is not None:
                        raise RuntimeError("Waitress exited before becoming ready.")
                    try:
                        with urlopen(base + "/healthz", timeout=1) as response:
                            assert response.status == 200
                            assert json.load(response) == {"status": "ok"}
                            assert response.headers["Cache-Control"] == "no-store"
                        break
                    except (URLError, TimeoutError):
                        if time.monotonic() > deadline:
                            raise RuntimeError("Waitress did not become healthy.")
                        time.sleep(0.15)
                with urlopen(base + "/login", timeout=3) as response:
                    assert response.status == 200
                    assert b"Welcome back" in response.read()
                    assert response.headers["X-Content-Type-Options"] == "nosniff"
                print("Waitress HTTP smoke test passed.")
            except Exception:
                log.flush()
                print(log_path.read_text(errors="replace"), file=sys.stderr)
                raise
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)


if __name__ == "__main__":
    main()
