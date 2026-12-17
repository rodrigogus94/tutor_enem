# Tutor Enem: imagem mínima, só com o que o app em execução precisa (sem pymupdf, sem pytest).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

# Dependências com versão fixa. Nenhum script de instalação do projeto é executado.
COPY requirements-web.lock ./
RUN pip install --no-cache-dir -r requirements-web.lock

COPY src ./src
COPY config ./config
COPY scripts/serve.py ./scripts/serve.py

# O banco e as imagens ficam fora da imagem (volume em /app/data): ver docker-compose.yml.
RUN useradd --system --uid 10001 tutor && mkdir -p /app/data && chown -R tutor /app/data
USER tutor

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/hoje', timeout=3)"

CMD ["python", "scripts/serve.py", "--host", "0.0.0.0", "--port", "8000"]
