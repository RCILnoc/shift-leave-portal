"""Production WSGI server entrypoint using Waitress (Windows & Linux compatible)."""
from __future__ import annotations

import os
import sys

from waitress import serve

from config.wsgi import application


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0").strip() or "0.0.0.0"
    port = int(os.environ.get("PORT", "8000"))
    threads = int(os.environ.get("WAITRESS_THREADS", "8"))
    print(f"Starting MPLS NOC AMS production server on http://{host}:{port} (threads={threads})")
    sys.stdout.flush()
    serve(application, host=host, port=port, threads=threads)


if __name__ == "__main__":
    main()
