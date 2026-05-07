"""BeatForge server launcher — called by start.bat / start.sh"""

import subprocess
import sys
import os
import json
import time
import webbrowser
import threading
import signal

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PID_FILE = os.path.join(SCRIPT_DIR, ".beatforge.pid")
PORT = 8000


def is_port_in_use(port):
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def kill_port_process(port):
    """Kill process occupying the given port (Windows)."""
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True
        )
        for line in result.stdout.splitlines():
            if f":{port}" in line and "LISTENING" in line:
                parts = line.split()
                pid = parts[-1]
                subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
                return True
    except Exception:
        pass
    return False


def open_browser():
    time.sleep(2)
    webbrowser.open(f"http://localhost:{PORT}")


def main():
    print()
    print("  =============================================")
    print("     BeatForge - Music Production System")
    print("  =============================================")
    print()

    # Check if already running
    if os.path.exists(PID_FILE):
        with open(PID_FILE) as f:
            data = json.load(f)
        old_pid = data.get("pid")
        if old_pid:
            # Check if process is alive
            try:
                os.kill(old_pid, 0)
                print(f"  [WARN] Server already running (PID: {old_pid})")
                ans = input("  Kill existing process? (y/n): ").strip().lower()
                if ans == "y":
                    os.kill(old_pid, signal.SIGTERM)
                    time.sleep(1)
                    print("  [OK] Process killed.")
                else:
                    return
            except (OSError, ProcessLookupError):
                pass
        os.remove(PID_FILE)

    # Check port
    if is_port_in_use(PORT):
        print(f"  [WARN] Port {PORT} is in use. Attempting to free it...")
        kill_port_process(PORT)
        time.sleep(1)
        if is_port_in_use(PORT):
            print(f"  [ERROR] Could not free port {PORT}.")
            input("  Press Enter to exit...")
            return

    print(f"  [INFO] Starting server on http://localhost:{PORT}")
    print(f"  [INFO] Press Ctrl+C to stop, or run stop.bat")
    print()

    # Open browser in background
    threading.Thread(target=open_browser, daemon=True).start()

    # Start uvicorn
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "beatforge.web.server:app",
         "--host", "0.0.0.0", "--port", str(PORT)],
        cwd=SCRIPT_DIR,
    )

    # Save PID
    with open(PID_FILE, "w") as f:
        json.dump({"pid": proc.pid}, f)

    try:
        proc.wait()
    except KeyboardInterrupt:
        print("\n  [INFO] Shutting down...")
        proc.terminate()
        proc.wait()
    finally:
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
        print("  [OK] Server stopped.")


if __name__ == "__main__":
    main()
