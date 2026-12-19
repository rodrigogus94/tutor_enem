# Site de aulas (PHP) para hospedar num servidor Linux. Contexto de build: a raiz do repositório.
#   docker compose -f deploy/docker-compose.yml build site
# A imagem NÃO leva banco, senha nem credencial: veja deploy/site.Dockerfile.dockerignore (só o que o site precisa).
FROM php:8.2-cli-bookworm

# pdo_sqlite, sqlite3, mbstring, curl e openssl já vêm na imagem oficial do PHP.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /var/www/tutor
COPY site ./site
COPY deploy/entrypoint-site.sh /usr/local/bin/entrypoint-site.sh

# O banco fica num volume (/var/www/data); a pasta database/outbox recebe os e-mails de teste (sem SMTP).
RUN chmod +x /usr/local/bin/entrypoint-site.sh \
 && mkdir -p /var/www/data /var/www/tutor/site/database/outbox \
 && chown -R www-data:www-data /var/www/data /var/www/tutor/site/database

USER www-data
WORKDIR /var/www/tutor/site
ENV PHP_CLI_SERVER_WORKERS=4 \
    TUTOR_SEM_CONFIG_LOCAL=1 \
    TUTOR_DB_FILE=/var/www/data/tutor.sqlite

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8080/index.php -o /dev/null || exit 1

ENTRYPOINT ["/usr/local/bin/entrypoint-site.sh"]
