# Build from the repository root:
#   docker build -f server/Dockerfile -t openhalal-server .
#   docker run --rm -p 8000:8000 openhalal-server
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# The engine has no dependencies and the server uses only the standard library, so nothing is installed.
# data/rules.json is the single source of truth; the package finds a copy next to its code.
COPY python/openhalal /app/openhalal
COPY data/rules.json /app/openhalal/rules.json
COPY server/openhalal_server.py /app/openhalal_server.py

RUN useradd --system --no-create-home --uid 10001 openhalal
USER openhalal

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]

CMD ["python", "openhalal_server.py", "--host", "0.0.0.0", "--port", "8000"]
