FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && install -d -m 700 -o 10001 /private/uploads
COPY auth.py api.py worker.py readiness.py schema.py profiles.py units.py exercises.py periods.py workout_entry.py body_entry.py source_editor.py source_history.py model_runtime.py model_notices.py ./
COPY import_preview.py import_text.py workout_import.py import_plan.py import_review.py import_write.py training_math.py analytics.py ./
COPY migrations ./migrations
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1
