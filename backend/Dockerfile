FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py db.py validasi.py ./

# docker build --target test backend
FROM base AS test
COPY tests ./tests
RUN python -m unittest discover -s tests -v

# tahap terakhir = image yang dijalankan
FROM base AS production
RUN useradd --uid 10001 --create-home appuser && mkdir /data && chown appuser /data
USER appuser
EXPOSE 5000
# Worker "sync": satu request sekali jalan. Waktu diuji dengan batas 0,5 CPU,
# 4 thread malah berebut dan throughput turun jauh. Kapasitas ditambah lewat replika.
CMD ["gunicorn", "--workers", "1", "--worker-class", "sync", "--bind", "0.0.0.0:5000", "app:create_app()"]
