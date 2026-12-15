import sys

# Windows consoles and redirected logs can default to cp1252, which can't encode
# the emoji and Arabic text the app prints; never let a log line crash the app.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from .config import settings