"""Start Zippto on a free loopback port and open it only after startup."""
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import ProxyHandler, build_opener


def launch():
    root = Path(__file__).resolve().parent
    for port in range(8501, 8512):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
                break
            except OSError:
                continue
    else:
        raise SystemExit("Ports 8501-8511 are occupied. Close unused dashboard windows and retry.")
    url = f"http://127.0.0.1:{port}"
    print("Starting Zippto. Keep this window open. Press Ctrl+C to stop.", flush=True)
    server = subprocess.Popen([
        sys.executable, "-m", "streamlit", "run", "app/main.py",
        "--server.address=127.0.0.1", f"--server.port={port}",
        "--server.headless=true", "--browser.gatherUsageStats=false",
    ], cwd=root)
    client = build_opener(ProxyHandler({}))
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if server.poll() is not None:
                raise SystemExit("Streamlit stopped. Check the startup message above.")
            try:
                with client.open(url + "/_stcore/health", timeout=2) as response:
                    healthy = response.read().strip() == b"ok"
                if healthy:
                    with client.open(url, timeout=3) as response:
                        if b"Streamlit" in response.read():
                            break
            except OSError:
                pass
            time.sleep(.5)
        else:
            raise SystemExit("Zippto did not respond within 90 seconds. Check the log above.")
        print("Zippto is ready. Open " + url, flush=True)
        if "--check" in sys.argv:
            return 0
        webbrowser.open_new_tab(url)
        return server.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait()


if __name__ == "__main__":
    sys.exit(launch())
