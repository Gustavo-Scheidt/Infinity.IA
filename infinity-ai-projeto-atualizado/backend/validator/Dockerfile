FROM python:3.11-slim

RUN pip install --no-cache-dir pytest==8.3.5

USER 65534:65534
WORKDIR /workspace
ENTRYPOINT ["python", "-m", "pytest"]
