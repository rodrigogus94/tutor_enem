# Serviço de IA (orquestrador, RAG por assunto, respostas salvas). Contexto de build: a raiz do repositório.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app
COPY requirements-web.lock ./
RUN pip install --no-cache-dir -r requirements-web.lock

COPY src ./src
COPY config ./config
COPY scripts/serve_ai.py ./scripts/serve_ai.py

# Índices e respostas salvas ficam num volume (/app/data/ai); o índice é refeito sozinho quando o conteúdo muda.
RUN useradd --system --uid 10001 tutor && mkdir -p /app/data/ai && chown -R tutor /app/data
USER tutor

EXPOSE 8788
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import socket; socket.create_connection(('127.0.0.1', 8788), 3)"

# Dentro da rede do compose o serviço escuta em 0.0.0.0; a porta NÃO é publicada no computador: só o contêiner do site a alcança.
CMD ["python", "scripts/serve_ai.py", "--host", "0.0.0.0", "--port", "8788"]
