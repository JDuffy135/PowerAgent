from contextlib import asynccontextmanager
import logging

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from poweragent.accounts.auth import router
from poweragent.accounts.profiles import router as profile_router
from poweragent.training.exercises import router as exercise_router
from poweragent.training.periods import router as period_router
from poweragent.records.workout_entry import router as workout_router
from poweragent.records.body_entry import router as body_entry_router
from poweragent.records.source_editor import router as source_editor_router
from poweragent.imports.preview import router as import_router
from poweragent.imports.review import router as review_router
from poweragent.analytics.services import router as analytics_router
from poweragent.search.services import router as search_router
from poweragent.chat.services import router as chat_router
from poweragent.models.notices import publish
from poweragent.models.runtime import models
from poweragent.core import diagnostics
from poweragent.core.readiness import connect, ready

diagnostics.configure()
log = logging.getLogger("poweragent.requests")


@asynccontextmanager
async def lifespan(app):
    try:
        with connect() as db:
            publish(db, models.disclosure())
    except (OSError, psycopg.Error):
        # The health endpoint reports storage readiness. Signup and session retry publication.
        pass
    yield


app = FastAPI(openapi_url=None, lifespan=lifespan)
app.include_router(router)
app.include_router(profile_router)
app.include_router(exercise_router)
app.include_router(period_router)
app.include_router(workout_router)
app.include_router(body_entry_router)
app.include_router(source_editor_router)
app.include_router(import_router)
app.include_router(review_router)
app.include_router(analytics_router)
app.include_router(search_router)
app.include_router(chat_router)


@app.middleware("http")
async def browser_boundary(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and (
        request.headers.get("origin") != "https://" + request.headers["host"]
        or request.headers.get("x-poweragent") != "1"
    ):
        return JSONResponse({"detail": "Use the PowerAgent site."}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


# Added last, so it also covers requests the boundary refuses.
app.middleware("http")(diagnostics.record)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    # FastAPI's default validation response can echo credentials.
    if request.url.path.startswith("/api/profile/"):
        fields = sorted({item["loc"][1] for item in error.errors()
                         if item["loc"][0] == "body" and len(item["loc"]) > 1})
        return JSONResponse({"detail": "Check the indicated profile fields.", "fields": fields}, 422)
    if request.url.path.startswith(("/api/workouts", "/api/body-entry", "/api/sources")):
        item = error.errors()[0]
        tags = {"exercise", "cardio", "circuit", "superset", "bodyweight", "measurements", "nutrition"}
        parts = [str(part) for part in item["loc"] if part not in {"body", "draft", *tags}]
        return JSONResponse({"detail": {
            "field": ".".join(parts), "message": item["msg"].removeprefix("Value error, "),
        }}, 422)
    if request.url.path.startswith("/api/periods"):
        year = next((item["msg"] for item in error.errors() if "looks mistyped" in item["msg"]), None)
        return JSONResponse({"detail": year.removeprefix("Value error, ") if year else
                             "Check the dates, assignments, and program labels."}, 422)
    if request.url.path.startswith("/api/analytics"):
        return JSONResponse({"detail": "Check the dates, measures, and filters."}, 422)
    if request.url.path.startswith("/api/search"):
        return JSONResponse({"detail": "Check the search text, dates, and filters."}, 422)
    return JSONResponse({"detail": "Check your input and try again."}, 422)


@app.exception_handler(psycopg.Error)
async def unavailable(request, error):
    # PostgreSQL text and JSON cannot hold a NUL character. Retrying would never succeed.
    if isinstance(error, psycopg.DataError) and error.sqlstate in {None, "22P05"}:
        return JSONResponse({"detail": "Remove unsupported control characters from the text."}, 422)
    log.error("database_error type=%s sqlstate=%s", type(error).__name__, error.sqlstate)
    return JSONResponse({"detail": "Database unavailable. Try again."}, 503)


@app.get("/api/health")
def health(response: Response):
    if not ready():
        response.status_code = 503
        return {"status": "unavailable"}
    return {"status": "ok"}
