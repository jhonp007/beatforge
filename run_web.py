"""Launch BeatForge web server."""

import webbrowser
import threading
import time
import sys

from beatforge.utils.logging_config import setup_logging


def main():
    setup_logging()

    try:
        import uvicorn
    except ImportError:
        print("Error: uvicorn not installed.")
        print("Install with: pip install fastapi uvicorn")
        sys.exit(1)

    port = 8000

    # Open browser after a short delay
    def open_browser():
        time.sleep(1.5)
        webbrowser.open(f"http://localhost:{port}")

    threading.Thread(target=open_browser, daemon=True).start()

    print()
    print("  =============================================")
    print("     BeatForge - Music Production System")
    print("  =============================================")
    print(f"     Server:  http://localhost:{port}")
    print("     Press Ctrl+C to stop")
    print("  =============================================")
    print()

    uvicorn.run(
        "beatforge.web.server:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
