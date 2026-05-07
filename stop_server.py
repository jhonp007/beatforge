"""BeatForge server stopper — called by stop.bat / stop.sh"""

import os
import sys
import json
import signal
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PID_FILE = os.path.join(SCRIPT_DIR, ".beatforge.pid")
PORT = 8000


def kill_port_process(port):
    """Kill process occupying the given port (Windows)."""
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True
        )
        killed = False
        for line in result.stdout.splitlines():
            if f":{port}" in line and "LISTENING" in line:
                parts = line.split()
                pid = parts[-1]
                subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
                print(f"  [OK] Killed process {pid} on port {port}")
                killed = True
        return killed
    except Exception:
        return False


def main():
    print()
    print("  Stopping BeatForge server...")
    print()

    found = False

    # Method 1: Kill by saved PID
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE) as f:
                data = json.load(f)
            pid = data.get("pid")
            if pid:
                try:
                    os.kill(pid, signal.SIGTERM)
                    print(f"  [OK] Server process ({pid}) stopped.")
                    found = True
                except (OSError, ProcessLookupError):
                    pass
        except Exception:
            pass
        os.remove(PID_FILE)

    # Method 2: Kill by port
    if kill_port_process(PORT):
        found = True

    if not found:
        print("  [INFO] No BeatForge server found running.")

    print()


if __name__ == "__main__":
    main()
