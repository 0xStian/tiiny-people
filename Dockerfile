# Tiiny People for a machine that is always on: a home server, a NAS or a Raspberry Pi.
#   docker compose up -d       with compose.yaml; then open http://<this machine's address>:8780/ on any device
# The guide explains it all: docs/GUIDE.md, "In a container".
#
# The image holds the program and nothing else: Python's standard library is all it uses, so no package is installed.
# Everything the town keeps is in /data: the worlds in /data/worlds, the login to the Tiiny in /data/tiiny.
FROM python:3.13-slim

ENV TIINY_PEOPLE_CONTAINER=1 \
    HOME=/data \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY LICENSE tiiny_people.py ./
COPY town/ ./town/
COPY static/ ./static/
COPY docker/start.py ./start.py

VOLUME /data
EXPOSE 8780
HEALTHCHECK --interval=20s --timeout=6s --start-period=20s CMD ["python3", "/app/start.py", "health"]
ENTRYPOINT ["python3", "/app/start.py"]

LABEL org.opencontainers.image.title="Tiiny People" \
      org.opencontainers.image.description="A small town that runs by itself, its every choice made by the AI models on a Tiiny" \
      org.opencontainers.image.source="https://github.com/0xStian/tiiny-people" \
      org.opencontainers.image.licenses="MIT"
