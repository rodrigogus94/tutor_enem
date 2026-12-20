#!/bin/sh
# Prepara o banco do site e sobe o servidor. Roda a cada início do contêiner; tudo é idempotente.
set -eu
cd /var/www/tutor/site
DB="${TUTOR_DB_FILE:-/var/www/data/tutor.sqlite}"
export TUTOR_DB_DSN="sqlite:${DB}"

if [ ! -s "${DB}" ]; then
  echo "=============================================================="
  echo " Primeira execução: criando o banco e o administrador."
  echo " ANOTE a senha que aparece abaixo: ela não será mostrada de novo."
  echo "=============================================================="
  php database/instalar.php --db="${DB}" --email="${TUTOR_ADMIN_EMAIL:-admin@tutor.local}"
  echo "=============================================================="
  echo " Para trocar a senha depois:"
  echo "   docker compose -f deploy/docker-compose.yml exec site php database/trocar-senha.php --db=${DB}"
  echo "=============================================================="
fi

php database/migrar.php --db="${DB}"
php database/atualizar-conteudo.php --db="${DB}"
php database/carregar-questoes.php --db="${DB}"      # questões do Enem (D47); sem o arquivo, só avisa e segue

echo "Tutor Enem (site) ouvindo em 0.0.0.0:8080 dentro do contêiner."
exec php -S 0.0.0.0:8080 -t public roteador.php
