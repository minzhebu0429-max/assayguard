"""Windows-only launcher smoke: real BAT, real loopback server, no browser."""
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    if os.name != "nt":
        print("Windows-only launcher smoke; skipped.")
        return
    # --help verifies argument forwarding without starting a server.
    command = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", "call", "start-windows.bat"]
    help_result = subprocess.run(command + ["--help"], cwd=ROOT, stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, errors="replace", timeout=25)
    assert help_result.returncode == 0, help_result.stdout + help_result.stderr
    assert "--port" in help_result.stdout and "--no-open" in help_result.stdout, help_result.stdout
    process = subprocess.Popen(command + ["--port", "0", "--no-open"], cwd=ROOT,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = queue.Queue()

    def reader():
        for line in process.stdout:
            lines.put(line)
        lines.put(None)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    transcript = []
    try:
        deadline = time.monotonic() + 30
        url = None
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=max(0.1, deadline - time.monotonic()))
            except queue.Empty:
                break
            if line is None:
                break
            transcript.append(line)
            match = re.search(r"AssayGuard: (http://127\.0\.0\.1:[0-9]+)", line)
            if match:
                url = match.group(1)
                break
        assert url, "Launcher did not start:\n" + "".join(transcript)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=10) as response:
            assert response.status == 200
            assert b"AssayGuard" in response.read()
        print("Windows launcher forwarded args and served the local interface.")
    finally:
        # Only terminate this launched cmd process and its server child tree.
        if process.poll() is None:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           capture_output=True, timeout=10, check=True)
        process.wait(timeout=10)
        thread.join(timeout=5)
        process.stdout.close()


if __name__ == "__main__":
    main()
