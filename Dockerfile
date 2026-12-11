FROM public.ecr.aws/docker/library/node:26-alpine AS frontend
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM public.ecr.aws/docker/library/python:3.15-alpine
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /app/dist ./frontend_dist
RUN python -m whitenoise.compress --no-brotli frontend_dist \
    && adduser -D app
USER app
EXPOSE 8000
# One worker keeps the in-memory cache and rate limits shared.
CMD ["sh", "-c", "gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} -k gthread --workers 1 --threads 4"]
