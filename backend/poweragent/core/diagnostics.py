"""Operational logs without personal text. Exception messages can quote records, so only types are kept."""
import logging
from pathlib import Path
from time import monotonic
import traceback
from uuid import uuid4

from fastapi.responses import JSONResponse

PACKAGE = Path(__file__).resolve().parents[1]
log = logging.getLogger("poweragent.requests")


def place(error):
    """The last line of our own code involved, such as chat/services.py:80."""
    for frame in reversed(traceback.extract_tb(error.__traceback__)):
        path = Path(frame.filename)
        if path.is_relative_to(PACKAGE):
            return f"{path.relative_to(PACKAGE)}:{frame.lineno}"
    return "library"


class WithoutContent(logging.Filter):
    """Servers log whole tracebacks for unexpected errors, including the message and its causes."""

    def filter(self, record):
        if record.exc_info and record.exc_info[1]:
            error = record.exc_info[1]
            record.msg, record.args = "unexpected_error type=%s at=%s", (type(error).__name__, place(error))
            record.exc_info = record.exc_text = None
        return True


def configure():
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    handler.addFilter(WithoutContent())
    root = logging.getLogger("poweragent")
    root.setLevel(logging.INFO)
    root.handlers = [handler]
    root.propagate = False
    for name in ("uvicorn.error", "asyncio"):
        logging.getLogger(name).addFilter(WithoutContent())


async def record(request, call_next):
    """Log the route template, never the address, which carries record IDs and search text."""
    start, key = monotonic(), uuid4()
    outcome = None
    try:
        response = await call_next(request)
    except Exception as error:
        outcome = f"{type(error).__name__} at={place(error)}"
        response = JSONResponse({"detail": "Something went wrong. Try again."}, 500)
    route = getattr(request.scope.get("route"), "path", "unmatched")
    status = response.status_code
    if status >= 400 or route != "/api/health":
        log.log(logging.ERROR if status >= 500 else logging.INFO,
                "request id=%s operation=%s %s status=%d duration_ms=%d%s", key, request.method, route, status,
                (monotonic() - start) * 1000, f" error={outcome}" if outcome else "")
    return response
