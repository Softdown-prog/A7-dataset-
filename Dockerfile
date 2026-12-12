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

# Optional Studio target. Keep the generator and training images independent of Skia.
FROM base AS graphics
COPY requirements-graphics.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libegl1 libfontconfig1 \
    && python -m pip install --no-cache-dir -r requirements-graphics.txt \
    && python -c "from a7_dataset.graphics_core.examples import shield; from a7_dataset.graphics_core import preview; preview(shield())"
ENTRYPOINT ["python", "-m", "a7_dataset.panel"]

FROM base AS generator
ENTRYPOINT ["python", "-m", "a7_dataset"]
