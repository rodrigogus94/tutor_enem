"""Lembretes por e-mail do site: script diário, arquivo .eml sem SMTP, SMTP de verdade (contra um servidor falso) e injeção de cabeçalhos."""
from __future__ import annotations

import base64
import email
import email.policy
import os
import shutil
import socket
import sqlite3
import subprocess
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PHP = shutil.which("php")

pytestmark = pytest.mark.skipif(PHP is None or not (SITE / "database" / "semente.json").exists(),
                                reason="PHP ou a semente do site não estão disponíveis")


def _php_args() -> list[str]:
    mods = subprocess.run([PHP, "-m"], capture_output=True, text=True, encoding="utf-8").stdout.lower()
    return [x for ext in ("pdo_sqlite", "sqlite3", "mbstring", "curl") if ext not in mods for x in ("-d", f"extension={ext}")]


def rodar(script: str, db: Path, *args: str, env: dict | None = None):
    e = {**os.environ, "TUTOR_DB_DSN": f"sqlite:{db.as_posix()}", "TUTOR_APP_DB": str(db.parent / "nao.db"), **(env or {})}
    return subprocess.run([PHP, *_php_args(), str(SITE / "database" / script), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=SITE, env=e)


@pytest.fixture()
def banco(tmp_path):
    db = tmp_path / "l.sqlite"
    r = rodar("instalar.php", db, f"--db={db}")
    assert r.returncode == 0, r.stderr
    con = sqlite3.connect(db)
    con.execute("INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em, google_sub, lembretes, email_verificado) "
                "VALUES ('Maria da Silva', 'maria@example.com', 'x', 'aluno', 1, 1, 'g-1', 1, 1)")
    con.execute("INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em, lembretes, email_verificado) "
                "VALUES ('Conta Com Senha', 'senha@example.com', 'x', 'aluno', 1, 1, 1, 0)")   # e-mail NÃO confirmado: nunca recebe
    con.execute("INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em, google_sub, lembretes) "
                "VALUES ('Sem Lembrete', 'sem@example.com', 'x', 'aluno', 1, 1, 'g-2', 0)")
    uid = con.execute("SELECT id FROM usuarios WHERE google_sub='g-1'").fetchone()[0]
    con.execute("INSERT INTO progresso (usuario_id, aula_id, status, atualizado_em) VALUES (?, 1, 'concluida', 1)", (uid,))
    con.commit()
    con.close()
    return db


def test_modo_de_teste_mostra_a_mensagem_e_nao_envia(banco):
    r = rodar("enviar-lembretes.php", banco, "--dry-run")
    assert r.returncode == 0, r.stderr
    assert "maria@example.com" in r.stdout and "Olá, Maria!" in r.stdout
    assert "1 de 72 aulas concluídas" in r.stdout and "/aula.php?id=" in r.stdout
    assert "sem@example.com" not in r.stdout, "quem não ligou os lembretes não recebe"
    assert "senha@example.com" not in r.stdout, "e-mail não confirmado (conta com senha) nunca recebe, mesmo com a opção ligada"
    assert not (SITE / "database" / "outbox").exists() or not list((SITE / "database" / "outbox").glob("*maria*"))
    con = sqlite3.connect(banco)
    assert con.execute("SELECT ultimo_lembrete FROM usuarios WHERE google_sub='g-1'").fetchone()[0] is None, "teste não marca como enviado"


def test_sem_smtp_vira_arquivo_eml_e_so_uma_vez_por_dia(banco):
    saida = SITE / "database" / "outbox"
    antes = set(saida.glob("*.eml")) if saida.exists() else set()
    r = rodar("enviar-lembretes.php", banco)
    assert r.returncode == 0 and "guardado em" in r.stdout, r.stdout + r.stderr
    novos = set(saida.glob("*.eml")) - antes
    try:
        assert len(novos) == 1
        msg = email.message_from_bytes(next(iter(novos)).read_bytes(), policy=email.policy.default)
        assert "maria@example.com" in str(msg["To"]) and str(msg["Subject"]) == "Tutor Enem: sua aula de hoje"
        corpo = msg.get_content()
        assert "Olá, Maria!" in corpo and "1 de 72 aulas concluídas" in corpo and "conta.php" in corpo
        r2 = rodar("enviar-lembretes.php", banco)
        assert "Ninguém para avisar hoje" in r2.stdout, "o segundo envio do mesmo dia não acontece"
    finally:
        for f in novos:
            f.unlink()


def test_cabecalhos_nao_podem_ser_injetados(tmp_path):
    codigo = tmp_path / "t.php"
    codigo.write_text("""<?php
require %r;
echo email_montar("alvo@example.com\\r\\nBcc: espiao@evil.com", "Oi\\r\\nBcc: x@evil.com", "corpo\\n.linha com ponto", "de@example.com");
""" % str(SITE / "app" / "email.php"), encoding="utf-8")
    r = subprocess.run([PHP, *_php_args(), str(codigo)], capture_output=True, text=True, encoding="utf-8")
    # o Python converte CRLF em LF ao ler a saída do PHP; o que importa é não haver linha de cabeçalho a mais
    cabecalhos = r.stdout.split("\n\n")[0].split("\n")
    assert not any(l.lower().startswith("bcc:") for l in cabecalhos), cabecalhos
    assert sum(1 for l in cabecalhos if l.startswith("To:")) == 1 and sum(1 for l in cabecalhos if l.startswith("Subject:")) == 1


class SmtpFalso:
    def __init__(self):
        self.porta = self._porta()
        self.comandos: list[str] = []
        self.dados = ""
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", self.porta))
        self.srv.listen(1)
        threading.Thread(target=self._servir, daemon=True).start()

    @staticmethod
    def _porta() -> int:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def _servir(self):
        con, _ = self.srv.accept()
        f = con.makefile("rwb")
        enviar = lambda t: (f.write((t + "\r\n").encode()), f.flush())  # noqa: E731
        enviar("220 falso pronto")
        while True:
            linha = f.readline().decode().rstrip("\r\n")
            self.comandos.append(linha)
            up = linha.upper()
            if up.startswith("EHLO"):
                enviar("250-falso\r\n250 AUTH LOGIN")
            elif up == "AUTH LOGIN":
                enviar("334 VXNlcm5hbWU6")
            elif len(self.comandos) >= 3 and self.comandos[-2].upper() == "AUTH LOGIN":
                enviar("334 UGFzc3dvcmQ6")
            elif len(self.comandos) >= 4 and self.comandos[-3].upper() == "AUTH LOGIN":
                enviar("235 ok")
            elif up.startswith("MAIL FROM") or up.startswith("RCPT TO"):
                enviar("250 ok")
            elif up == "DATA":
                enviar("354 mande")
                linhas = []
                while True:
                    l = f.readline().decode().rstrip("\r\n")
                    if l == ".":
                        break
                    linhas.append(l)
                self.dados = "\n".join(linhas)
                enviar("250 aceito")
            elif up == "QUIT":
                enviar("221 tchau")
                break
        con.close()


def test_smtp_de_verdade_contra_um_servidor_falso(banco):
    falso = SmtpFalso()
    r = rodar("enviar-lembretes.php", banco, env={"TUTOR_SMTP_HOST": "127.0.0.1", "TUTOR_SMTP_PORT": str(falso.porta),
                                                  "TUTOR_SMTP_SEGURANCA": "nenhuma", "TUTOR_SMTP_USUARIO": "usuario@example.com",
                                                  "TUTOR_SMTP_SENHA": "s3nha", "TUTOR_SMTP_REMETENTE": "avisos@example.com"})
    assert r.returncode == 0 and "enviado por SMTP" in r.stdout, r.stdout + r.stderr
    time.sleep(0.2)
    cmds = falso.comandos
    assert "MAIL FROM:<avisos@example.com>" in cmds and "RCPT TO:<maria@example.com>" in cmds
    i = cmds.index("AUTH LOGIN")
    assert base64.b64decode(cmds[i + 1]).decode() == "usuario@example.com" and base64.b64decode(cmds[i + 2]).decode() == "s3nha"
    assert "Subject: =?UTF-8?B?" in falso.dados and "To: <maria@example.com>" in falso.dados


def test_smtp_com_senha_sem_criptografia_para_fora_do_computador_e_recusado(banco):
    r = rodar("enviar-lembretes.php", banco, env={"TUTOR_SMTP_HOST": "smtp.exemplo.invalid", "TUTOR_SMTP_SEGURANCA": "nenhuma",
                                                  "TUTOR_SMTP_USUARIO": "u", "TUTOR_SMTP_SENHA": "s"})
    assert "falhou" in r.stderr
    con = sqlite3.connect(banco)
    assert con.execute("SELECT ultimo_lembrete FROM usuarios WHERE google_sub='g-1'").fetchone()[0] is None


def test_variavel_de_ambiente_vence_o_arquivo_local_e_o_arquivo_vence_o_padrao(tmp_path):
    """config.local.php muda os padrões, mas o que o script ou o teste define no ambiente sempre manda."""
    app = tmp_path / "app"
    app.mkdir()
    shutil.copy(SITE / "app" / "config.php", app / "config.php")
    (app / "config.local.php").write_text("<?php return ['contato_email' => 'local@exemplo.com', 'smtp_host' => 'smtp-local', 'aluno_unico' => true];", encoding="utf-8")
    (tmp_path / "t.php").write_text("<?php require __DIR__ . '/app/config.php';"
                                    "echo config('contato_email'), '|', config('smtp_host'), '|', var_export(config('aluno_unico'), true), '|', config('smtp_port');",
                                    encoding="utf-8")
    env = {**os.environ, "TUTOR_CONTATO_EMAIL": "ambiente@exemplo.com", "TUTOR_ALUNO_UNICO": "0", "TUTOR_SMTP_PORT": "2525", "TUTOR_SEM_CONFIG_LOCAL": "0"}   # este teste PRECISA ler o config.local.php (o conftest o ignora nos outros)
    r = subprocess.run([PHP, *_php_args(), str(tmp_path / "t.php")], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert r.stdout.strip() == "ambiente@exemplo.com|smtp-local|false|2525", r.stdout + r.stderr


def test_migracao_adiciona_email_verificado_sem_perder_dados(tmp_path):
    """O banco criado antes das contas com senha ganha a coluna; quem entrou pelo Google vira verificado; nada se perde."""
    db = tmp_path / "antigo.sqlite"
    assert rodar("instalar.php", db, f"--db={db}").returncode == 0
    con = sqlite3.connect(db)
    con.execute("INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em, google_sub) VALUES ('G', 'g@example.com', 'x', 'aluno', 1, 1, 'sub-1')")
    con.execute("INSERT INTO usuarios (nome, email, senha_hash, papel, ativo, criado_em) VALUES ('S', 's@example.com', 'x', 'aluno', 1, 1)")
    con.execute("INSERT INTO progresso (usuario_id, aula_id, status, atualizado_em) VALUES (1, 1, 'concluida', 1)")
    con.execute("ALTER TABLE usuarios DROP COLUMN email_verificado")       # volta ao estado anterior
    con.commit()
    con.close()
    r = rodar("migrar.php", db, f"--db={db}")
    assert r.returncode == 0 and "usuarios.email_verificado" in r.stdout, r.stdout + r.stderr
    con = sqlite3.connect(db)
    assert dict(con.execute("SELECT email, email_verificado FROM usuarios WHERE email IN ('g@example.com', 's@example.com')").fetchall()) == \
        {"g@example.com": 1, "s@example.com": 0}
    assert con.execute("SELECT COUNT(*) FROM progresso").fetchone()[0] == 1
    assert "Nada a fazer" in rodar("migrar.php", db, f"--db={db}").stdout, "rodar de novo não muda nada"
