from fastapi import FastAPI, Response

from readiness import ready

app = FastAPI(openapi_url=None)


@app.get("/api/health")
def health(response: Response):
    if not ready():
        response.status_code = 503
        return {"status": "unavailable"}
    return {"status": "ok"}
