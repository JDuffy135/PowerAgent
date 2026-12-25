import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from auth import router
from readiness import ready

app = FastAPI(openapi_url=None)
app.include_router(router)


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


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    # FastAPI's default validation response can echo credentials.
    return JSONResponse({"detail": "Check your input and try again."}, 422)


@app.exception_handler(psycopg.Error)
async def unavailable(request, error):
    return JSONResponse({"detail": "Database unavailable. Try again."}, 503)


@app.get("/api/health")
def health(response: Response):
    if not ready():
        response.status_code = 503
        return {"status": "unavailable"}
    return {"status": "ok"}
