# Build PairWise Rx React shell (served by FastAPI on :8000)
FROM node:20-bookworm-slim AS portal_build
WORKDIR /pb
COPY portal/package.json portal/package-lock.json ./
COPY portal/client ./client
COPY portal/server ./server
RUN npm ci && npm run build

# Pharmacy API + static frontends
FROM python:3.12-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/fastapi

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY fastapi/ /app/fastapi/
COPY frontend/ /app/frontend/
COPY scripts/build_demo_db.py /app/scripts/
COPY --from=portal_build /pb/client/dist /app/portal/client/dist

WORKDIR /app/fastapi

# Everything the app needs is built into the image, so there is no outside database to expire.
# New accounts and orders last until the next restart. To keep them, point DATABASE_URL at a
# persistent disk or a hosted database.
ENV DATABASE_URL=sqlite:////app/data/pharmacy.db
RUN mkdir -p /app/data && python /app/scripts/build_demo_db.py

# Render and other hosts set PORT; default 8000 for local `docker run` without -p semantics.
EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
