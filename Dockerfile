FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr poppler-utils util-linux && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home faresight && mkdir /store && chown faresight /store
COPY *.py airports.tsv ./
COPY infra/check_release.py /app/check_release.py
COPY web/ web/
ENV DATA_DIR=/store PYTHONDONTWRITEBYTECODE=1
USER faresight
EXPOSE 8000
HEALTHCHECK --interval=30s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/healthz', timeout=4)"
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
