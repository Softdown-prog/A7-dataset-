FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY a7_dataset ./a7_dataset
ENTRYPOINT ["python", "-m", "a7_dataset"]
