"""Monta o pacote do site para subir numa hospedagem compartilhada (PHP + FTP/Gerenciador de arquivos), D44.

Uso:  python scripts/empacotar_hospedagem.py --email-admin voce@exemplo.com [--contato voce@exemplo.com] [--dominio estudo.exemplo.com.br]

O que faz (tudo local, nada é enviado a lugar nenhum):
  1. copia só o que o site precisa (sem testes, bancos, backups, atalhos .cmd nem segredos locais);
  2. cria um banco SQLite NOVO e limpo, com o conteúdo, e o administrador com uma senha aleatória (mostrada uma vez, aqui no terminal);
  3. escreve app/config.local.php com a configuração de site público (cada pessoa com a sua conta) e SEM nenhuma chave;
  4. põe .htaccess que escondem app/ e database/ se o domínio apontar para a pasta errada;
  5. cria verificar-<código>.php (uma página que só diz a versão do PHP e as extensões; apague depois de usar);
  6. gera dist/tutor-enem-hospedagem.zip.
Pré-requisito: o comando `php` (com pdo_sqlite) neste computador, só para criar o banco.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import secrets
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DB_SCRIPTS = ("esquema.sqlite.sql", "esquema.mysql.sql", "semente.json", "instalar.php", "migrar.php", "atualizar-conteudo.php",
              "enviar-lembretes.php", "trocar-senha.php")
SKIP_DIRS = {"__pycache__", "testes", ".git"}
SKIP_FILES = {"config.local.php", "ia-token.local"}
SKIP_SUFFIXES = (".sqlite", ".sqlite-journal", ".cmd", ".log", ".pyc")

HTACCESS_NEGA = """# Bloqueia o acesso direto pela web (Apache). Em servidores Nginx este arquivo é ignorado: aponte o domínio para a pasta public.
<IfModule mod_authz_core.c>
    Require all denied
</IfModule>
<IfModule !mod_authz_core.c>
    Order allow,deny
    Deny from all
</IfModule>
"""
HTACCESS_RAIZ = """# Só vale se o domínio apontar para a pasta do site (e não para public/). O ideal é apontar o domínio para public/.
Options -Indexes
<IfModule mod_rewrite.c>
    RewriteEngine On
    RewriteRule ^(app|database|testes)(/|$) - [F,L]
    RewriteRule \\.(sqlite|sqlite-journal|bak.*|local)$ - [F,L]
    RewriteCond %{REQUEST_URI} !^/public/
    RewriteRule ^(.*)$ public/$1 [L]
</IfModule>
"""
HTACCESS_PUBLICO = """Options -Indexes
<FilesMatch "\\.(sqlite|sqlite-journal|bak.*|local|sql|json)$">
    <IfModule mod_authz_core.c>
        Require all denied
    </IfModule>
    <IfModule !mod_authz_core.c>
        Order allow,deny
        Deny from all
    </IfModule>
</FilesMatch>
"""
VERIFICAR = """<?php
// Página TEMPORÁRIA de conferência da hospedagem: só mostra a versão do PHP e as extensões que o site usa. APAGUE depois de olhar.
header('Content-Type: text/plain; charset=utf-8');
header('X-Robots-Tag: noindex');
$precisa = ['pdo_sqlite' => 'banco SQLite (o caminho testado)', 'sqlite3' => 'SQLite', 'mbstring' => 'textos com acento', 'curl' => 'chat de IA, login do Google e e-mail',
            'openssl' => 'HTTPS e o login do Google', 'json' => 'JSON', 'session' => 'login', 'pdo_mysql' => '(opcional) só se for usar MySQL'];
echo "PHP " . PHP_VERSION . (version_compare(PHP_VERSION, '8.2.0', '>=') ? "  [ok, o site pede 8.2 ou mais]\\n" : "  [ATENÇÃO: o site pede 8.2 ou mais; troque a versão do PHP no painel]\\n");
foreach ($precisa as $ext => $para) {
    echo str_pad($ext, 12) . (extension_loaded($ext) ? '[ok]      ' : '[FALTA]   ') . $para . "\\n";
}
$base = dirname(__DIR__);
echo "\\nPasta do site: $base\\n";
$bd = $base . '/database';
echo 'Pasta database existe: ' . (is_dir($bd) ? 'sim' : 'NÃO') . '; PHP consegue escrever nela: ' . (is_writable($bd) ? 'sim' : 'NÃO (ajuste a permissão para 755 ou 775)') . "\\n";
echo 'Banco existe: ' . (is_file($bd . '/tutor.sqlite') ? 'sim' : 'NÃO') . '; PHP consegue escrever nele: ' . (is_writable($bd . '/tutor.sqlite') ? 'sim' : 'NÃO') . "\\n";
echo 'HTTPS nesta visita: ' . ((!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'sim' : 'não (ative o certificado SSL gratuito no painel antes de abrir o site)') . "\\n";
echo "\\nApague este arquivo agora.\\n";
"""


def config_local(contato: str, dominio: str) -> str:
    redir = f"https://{dominio}/google-callback.php" if dominio else ""
    return f"""<?php
// Configuração deste servidor (gerada por scripts/empacotar_hospedagem.py). NUNCA vai para o Git nem para uma imagem.
// Para ligar o login do Google, preencha as duas chaves abaixo (veja site/GOOGLE.md). Sem elas, o site usa só e-mail e senha.
return [
    'aluno_unico'          => false,      // site público: cada pessoa com a sua conta e o seu progresso
    'cadastro_senha'       => true,
    'forcar_https'         => {'true' if dominio else 'false'},      // o cookie de login só trafega por HTTPS (ative o SSL no painel)
    'contato_email'        => {contato!r},
    'app_url'              => '',         // o app de questões não está nesta hospedagem
    'google_client_id'     => '',
    'google_client_secret' => '',
    'google_redirect_uri'  => {redir!r},
    // Chat de dúvidas e cronograma com IA: precisam do serviço de IA em Python, que NÃO roda em hospedagem compartilhada.
    // Deixe 'ia_url' e 'ia_token' vazios (o chat some) ou aponte para o seu serviço de IA publicado em outro lugar.
    'ia_url'               => '',
    'ia_token'             => '',
    // Lembretes por e-mail (opcional): preencha com os dados SMTP da sua hospedagem.
    // 'smtp_host' => 'mail.seudominio.com.br', 'smtp_port' => 587, 'smtp_usuario' => '', 'smtp_senha' => '', 'smtp_seguranca' => 'starttls', 'smtp_remetente' => '',
];
"""


def copy_tree(src: Path, dst: Path, skip_prefix: tuple[str, ...] = ()) -> None:
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if skip_prefix and rel.parts[:len(skip_prefix)] == skip_prefix:
            continue
        if any(part in SKIP_DIRS for part in rel.parts) or p.name in SKIP_FILES or p.suffix in SKIP_SUFFIXES or ".bak" in p.name:
            continue
        target = dst / rel
        if p.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)


def build(out_dir: Path, email_admin: str, contato: str = "", dominio: str = "", php: str | None = None, create_db: bool = True) -> dict:
    out_dir = Path(out_dir)
    stage = out_dir / "tutor-enem"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (stage / "database").mkdir(parents=True)
    copy_tree(SITE / "app", stage / "app")
    copy_tree(SITE / "public", stage / "public", skip_prefix=("assets", "questoes"))       # as imagens das questões vão num zip à parte (são ~55 MB)
    for name in DB_SCRIPTS:
        shutil.copy2(SITE / "database" / name, stage / "database" / name)
    (stage / "database" / "outbox").mkdir()
    questoes = SITE / "database" / "questoes.json"
    if questoes.is_file():                                      # questões do Enem do site (D47): gerado por scripts/export_site_questoes.py
        shutil.copy2(questoes, stage / "database" / "questoes.json")
    (stage / "app" / "config.local.php").write_text(config_local(contato or email_admin, dominio), encoding="utf-8")
    (stage / ".htaccess").write_text(HTACCESS_RAIZ, encoding="utf-8")
    (stage / "app" / ".htaccess").write_text(HTACCESS_NEGA, encoding="utf-8")
    (stage / "database" / ".htaccess").write_text(HTACCESS_NEGA, encoding="utf-8")
    (stage / "public" / ".htaccess").write_text(HTACCESS_PUBLICO, encoding="utf-8")
    codigo = secrets.token_hex(6)
    verificar = f"verificar-{codigo}.php"
    (stage / "public" / verificar).write_text(VERIFICAR, encoding="utf-8")
    info = {"pasta": stage, "verificar": verificar, "banco": None}
    if create_db:
        php = php or shutil.which("php")
        if not php:
            raise SystemExit("O comando php não foi encontrado: ele é preciso só para criar o banco do pacote.")
        cmd = [php] + (["-d", "extension=pdo_sqlite", "-d", "extension=sqlite3"] if os.name == "nt" else []) + [
            str(SITE / "database" / "instalar.php"), f"--db={stage / 'database' / 'tutor.sqlite'}", f"--email={email_admin}"]
        env = {**os.environ, "TUTOR_SEM_CONFIG_LOCAL": "1"}
        r = subprocess.run(cmd, cwd=SITE, env=env, capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            raise SystemExit("Falha ao criar o banco:\n" + r.stdout + r.stderr)
        info["banco"] = stage / "database" / "tutor.sqlite"
        info["saida_instalador"] = r.stdout
    zip_path = out_dir.parent / "tutor-enem-hospedagem.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(stage.rglob("*")):
            if p.is_file():
                z.write(p, Path("tutor-enem") / p.relative_to(stage))
    info["zip"] = zip_path
    imgs = SITE / "public" / "assets" / "questoes"
    info["zip_questoes"] = None
    if imgs.is_dir() and any(imgs.iterdir()):
        zq = out_dir.parent / "tutor-enem-questoes.zip"
        with zipfile.ZipFile(zq, "w", zipfile.ZIP_STORED) as z:            # WebP já é comprimido: guardar sem recomprimir é mais rápido
            for p in sorted(imgs.rglob("*")):
                if p.is_file():
                    z.write(p, Path("tutor-enem") / "public" / "assets" / "questoes" / p.relative_to(imgs))
        info["zip_questoes"] = zq
    info["sha256"] = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    return info


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email-admin", required=True, help="e-mail do administrador do site")
    ap.add_argument("--contato", default="", help="e-mail de contato mostrado na política de privacidade (padrão: o do administrador)")
    ap.add_argument("--dominio", default="", help="domínio do site, sem https:// (ex.: estudo.exemplo.com.br); preenche o retorno do login do Google")
    ap.add_argument("--saida", default=str(ROOT / "dist" / "hospedagem"))
    args = ap.parse_args()
    info = build(Path(args.saida), args.email_admin, args.contato, args.dominio.strip().lower().removeprefix("https://").strip("/"))
    print(info["saida_instalador"].strip())
    print("\n" + "=" * 70)
    print(f"Pacote pronto: {info['zip']}")
    print(f"sha256: {info['sha256']}")
    if info.get("zip_questoes"):
        print(f"Imagens das questões (envie e extraia por cima, na mesma pasta do primeiro zip): {info['zip_questoes']}")
    else:
        print("Sem imagens de questões (rode python scripts/export_site_questoes.py antes, se quiser a prática de questões no site).")
    print(f"Página de conferência (apague depois de usar): public/{info['verificar']}")
    print("A senha do administrador aparece UMA vez, acima. Anote agora.")
    print("=" * 70)


if __name__ == "__main__":
    main()
