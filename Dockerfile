FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY requirements-panel.txt .
RUN pip install --no-cache-dir -r requirements-panel.txt
COPY a7_dataset ./a7_dataset

# Optional CPU trainer; default image remains generator-only.
FROM base AS training
ARG TORCH_VERSION=2.9.1
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch==${TORCH_VERSION}"
COPY experiments ./experiments
ENTRYPOINT ["python", "-m", "experiments.primitive_pilot"]

FROM base AS generator
ENTRYPOINT ["python", "-m", "a7_dataset"]
