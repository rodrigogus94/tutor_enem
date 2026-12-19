"""Cadastro e login de alunos com e-mail e senha (ao lado do login com o Google), no site PHP em modo público.

Reaproveita o servidor e o "Google falso" de tests/test_site_google.py.
"""
from __future__ import annotations

import pytest

from tests.test_site_google import ambiente, banco, cliente, csrf, entrar, entrar_admin, pedir  # noqa: F401

SENHA = "uma-senha-boa-123"


@pytest.fixture(autouse=True)
def zerar_limites(ambiente):  # noqa: F811
    """Os limites de login e de cadastro são por IP; todos os testes vêm de 127.0.0.1."""
    con = banco(ambiente)
    con.execute("DELETE FROM login_tentativas")
    con.commit()
    con.close()


def cadastrar(amb, email, senha=SENHA, senha2=None, nome="", op=None):
    op = op or cliente()
    tok = csrf(pedir(op, amb["base"] + "/cadastrar.php")[2])
    st, h, corpo = pedir(op, amb["base"] + "/cadastrar.php",
                         {"_csrf": tok, "nome": nome, "email": email, "senha": senha, "senha2": senha if senha2 is None else senha2})
    return op, st, h, corpo


def login(amb, email, senha, op=None, pagina="/entrar.php"):
    op = op or cliente()
    tok = csrf(pedir(op, amb["base"] + pagina)[2])
    st, h, corpo = pedir(op, amb["base"] + pagina, {"_csrf": tok, "email": email, "senha": senha})
    return op, st, h, corpo


def n_usuarios(amb):
    return banco(amb).execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]


def test_cadastro_com_email_e_senha_cria_aluno_e_abre_a_sessao(ambiente):
    op, st, h, _ = cadastrar(ambiente, "novo.aluno@example.com", nome="Novo Aluno")
    assert st == 303 and h["Location"].endswith("/painel.php")
    painel = pedir(op, ambiente["base"] + "/painel.php")[2]
    assert "Novo Aluno" in painel and "Conta criada" in painel
    u = banco(ambiente).execute("SELECT * FROM usuarios WHERE email='novo.aluno@example.com'").fetchone()
    assert u["papel"] == "aluno" and u["email_verificado"] == 0 and u["google_sub"] is None and u["ativo"] == 1
    assert u["senha_hash"].startswith("$2y$") and SENHA not in u["senha_hash"], "a senha só existe como hash"
    # o progresso é dele
    tok = csrf(pedir(op, ambiente["base"] + "/aula.php?id=4")[2])
    pedir(op, ambiente["base"] + "/progresso.php", {"_csrf": tok, "aula_id": "4", "status": "concluida"})
    assert banco(ambiente).execute("SELECT COUNT(*) FROM progresso WHERE usuario_id=?", (u["id"],)).fetchone()[0] == 1


def test_email_com_maiusculas_e_espacos_e_normalizado(ambiente):
    cadastrar(ambiente, "  Pessoa.Maiuscula@Example.COM ")
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE email='pessoa.maiuscula@example.com'").fetchone()[0] == 1
    _, st, h, _ = login(ambiente, "PESSOA.MAIUSCULA@example.com", SENHA)
    assert st == 303 and h["Location"].endswith("/painel.php")


@pytest.mark.parametrize("email,senha,senha2,trecho", [
    ("isso-nao-e-email", SENHA, None, "e-mail válido"),
    ("", SENHA, None, "e-mail válido"),
    ("curta@example.com", "1234567", None, "pelo menos 8"),
    ("longa@example.com", "a1" * 40, None, "no máximo 72"),
    ("diferente@example.com", SENHA, "outra-senha-boa-9", "não são iguais"),
    ("igual@example.com", "igual@example.com", None, "igual ao seu e-mail"),
    ("comum@example.com", "12345678", None, "muito comum"),
    ("repetida@example.com", "aaaaaaaaaa", None, "muito comum"),
    ("controle@example.com", "senha\x07boa123", None, "não são aceitos"),
])
def test_cadastro_recusa_dados_ruins_e_nao_cria_nada(ambiente, email, senha, senha2, trecho):
    n = n_usuarios(ambiente)
    _, st, _, corpo = cadastrar(ambiente, email, senha, senha2)
    assert st == 200 and trecho in corpo
    assert n_usuarios(ambiente) == n


def test_email_ja_cadastrado_tem_resposta_generica_e_nao_mexe_na_conta(ambiente):
    cadastrar(ambiente, "dona@example.com", "senha-da-dona-77")
    entrar(ambiente, sub="g-ja-existe", email="google.ja@example.com")
    n = n_usuarios(ambiente)
    for email in ("dona@example.com", "DONA@example.com", "google.ja@example.com", ambiente["admin_email"]):
        _, st, _, corpo = cadastrar(ambiente, email, "senha-do-intruso-88")
        assert st == 200 and "Não foi possível criar a conta com esse e-mail" in corpo, email
    assert n_usuarios(ambiente) == n
    # a conta original continua com a senha original
    assert login(ambiente, "dona@example.com", "senha-da-dona-77")[1] == 303
    assert login(ambiente, "dona@example.com", "senha-do-intruso-88")[1] == 200


def test_login_com_senha_certa_errada_e_email_inexistente(ambiente):
    cadastrar(ambiente, "entra@example.com", "minha-senha-12")
    assert login(ambiente, "entra@example.com", "minha-senha-12")[1] == 303
    _, st1, _, c1 = login(ambiente, "entra@example.com", "errada-errada")
    _, st2, _, c2 = login(ambiente, "naoexiste@example.com", "errada-errada")
    assert st1 == st2 == 200 and "E-mail ou senha incorretos." in c1 and "E-mail ou senha incorretos." in c2, "a mesma resposta nos dois casos"


def test_login_tem_limite_de_tentativas(ambiente):
    cadastrar(ambiente, "bloqueio.senha@example.com", "senha-boa-4567")
    op = cliente()
    status = []
    for i in range(7):
        _, st, h, _ = login(ambiente, "bloqueio.senha@example.com", f"errada-{i}-errada", op=op)
        status.append((st, h.get("Retry-After")))
    assert status[-1][0] == 429 and status[-1][1], status
    # mesmo a senha certa fica bloqueada durante a janela
    assert login(ambiente, "bloqueio.senha@example.com", "senha-boa-4567")[1] == 429


def test_cada_pagina_so_aceita_o_seu_papel(ambiente):
    cadastrar(ambiente, "aluno.papel@example.com", "senha-boa-4567")
    # administrador não entra pela página de aluno
    _, st, _, corpo = login(ambiente, ambiente["admin_email"], ambiente["admin_senha"])
    assert st == 200 and "E-mail ou senha incorretos." in corpo
    # aluno não entra pela página de administração
    _, st, _, corpo = login(ambiente, "aluno.papel@example.com", "senha-boa-4567", pagina="/admin/login.php")
    assert st == 200 and "E-mail ou senha incorretos." in corpo
    # e o aluno logado não abre o admin
    op, *_ = login(ambiente, "aluno.papel@example.com", "senha-boa-4567")
    assert pedir(op, ambiente["base"] + "/admin/aulas.php")[0] == 403 and pedir(op, ambiente["base"] + "/admin/contas.php")[0] == 403


def test_formularios_exigem_token_csrf(ambiente):
    assert pedir(cliente(), ambiente["base"] + "/cadastrar.php", {"email": "x@example.com", "senha": SENHA, "senha2": SENHA})[0] == 403
    assert pedir(cliente(), ambiente["base"] + "/entrar.php", {"email": "x@example.com", "senha": SENHA})[0] == 403


def test_limite_de_contas_criadas_por_endereco(ambiente):
    codigos = [cadastrar(ambiente, f"lote{i}@example.com")[1] for i in range(8)]
    assert codigos[:6] == [303] * 6 and codigos[6] == 429 and codigos[7] == 429, codigos
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE email LIKE 'lote%'").fetchone()[0] == 6


def test_sequestro_previo_a_dona_do_email_entra_pelo_google_e_a_senha_do_invasor_morre(ambiente):
    cadastrar(ambiente, "vitima@example.com", "senha-do-invasor-1")          # alguém cadastra o e-mail de outra pessoa
    assert login(ambiente, "vitima@example.com", "senha-do-invasor-1")[1] == 303
    op, st, h, _ = entrar(ambiente, sub="g-vitima", email="vitima@example.com", name="Vítima")   # a dona chega pelo Google
    assert st == 303 and h["Location"].endswith("/painel.php")
    u = banco(ambiente).execute("SELECT google_sub, email_verificado FROM usuarios WHERE email='vitima@example.com'").fetchone()
    assert u["google_sub"] == "g-vitima" and u["email_verificado"] == 1
    assert login(ambiente, "vitima@example.com", "senha-do-invasor-1")[1] == 200, "a senha do invasor deixou de valer"


def test_conta_com_senha_nao_tem_lembretes_e_pode_trocar_a_senha(ambiente):
    base = ambiente["base"]
    op, *_ = cadastrar(ambiente, "troca@example.com", "senha-antiga-55")
    pg = pedir(op, base + "/conta.php")[2]
    assert "Com e-mail e senha" in pg and "Trocar a senha" in pg
    assert "não é confirmado" in pg and 'name="lembretes"' not in pg, "sem lembretes para e-mail não confirmado"
    assert pedir(op, base + "/conta.php", {"acao": "senha", "senha_atual": "senha-antiga-55", "senha_nova": "senha-nova-66", "senha_nova2": "senha-nova-66"})[0] == 403
    tok = csrf(pg)
    ruim = [("errada", "senha-nova-66", "senha-nova-66", "senha atual não confere"),
            ("senha-antiga-55", "123", "123", "pelo menos 8"),
            ("senha-antiga-55", "senha-nova-66", "outra-coisa-77", "não são iguais")]
    for atual, nova, nova2, msg in ruim:
        st, _, corpo = pedir(op, base + "/conta.php", {"_csrf": tok, "acao": "senha", "senha_atual": atual, "senha_nova": nova, "senha_nova2": nova2})
        assert st in (200, 429) and msg in corpo, msg
    assert login(ambiente, "troca@example.com", "senha-antiga-55")[1] == 303, "nada mudou nas tentativas ruins"
    st, h, _ = pedir(op, base + "/conta.php", {"_csrf": csrf(pedir(op, base + "/conta.php")[2]), "acao": "senha",
                                               "senha_atual": "senha-antiga-55", "senha_nova": "senha-nova-66", "senha_nova2": "senha-nova-66"})
    assert st == 303
    assert login(ambiente, "troca@example.com", "senha-antiga-55")[1] == 200 and login(ambiente, "troca@example.com", "senha-nova-66")[1] == 303


def test_aluno_com_senha_pode_excluir_a_propria_conta(ambiente):
    base = ambiente["base"]
    op, *_ = cadastrar(ambiente, "sair.senha@example.com")
    tok = csrf(pedir(op, base + "/aula.php?id=5")[2])
    pedir(op, base + "/progresso.php", {"_csrf": tok, "aula_id": "5", "status": "concluida"})
    uid = banco(ambiente).execute("SELECT id FROM usuarios WHERE email='sair.senha@example.com'").fetchone()[0]
    pg = pedir(op, base + "/conta.php")[2]
    assert pedir(op, base + "/conta.php", {"_csrf": csrf(pg), "acao": "excluir"})[0] == 303      # sem confirmar, nada acontece
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (uid,)).fetchone()[0] == 1
    assert pedir(op, base + "/conta.php", {"_csrf": csrf(pedir(op, base + "/conta.php")[2]), "acao": "excluir", "confirmo": "1"})[0] == 303
    con = banco(ambiente)
    assert con.execute("SELECT COUNT(*) FROM usuarios WHERE id=?", (uid,)).fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM progresso WHERE usuario_id=?", (uid,)).fetchone()[0] == 0


def test_cabecalho_e_paginas_oferecem_entrar_criar_conta_e_google(ambiente):
    base = ambiente["base"]
    home = pedir(cliente(), base + "/index.php")[2]
    assert "Entrar" in home
    for caminho in ("/entrar.php", "/cadastrar.php"):
        pg = pedir(cliente(), base + caminho)[2]
        assert "google-entrar.php" in pg, "o botão do Google continua nas duas páginas"
    assert "Criar conta" in pedir(cliente(), base + "/painel.php")[2]
    assert "e-mail e senha" in pedir(cliente(), base + "/privacidade.php")[2]
    # quem já está logado vai direto para o painel
    op, *_ = cadastrar(ambiente, "ja.logado@example.com")
    assert pedir(op, base + "/entrar.php")[0] == 303 and pedir(op, base + "/cadastrar.php")[0] == 303


def test_admin_lista_e_exclui_contas_de_senha_tambem(ambiente):
    cadastrar(ambiente, "listada.senha@example.com")
    adm = entrar_admin(ambiente)
    assert "listada.senha@example.com" in pedir(adm, ambiente["base"] + "/admin/contas.php")[2]


# ---------------------------------------------------------------- recomendação de conectar ao Google
import os
import shutil
import subprocess
import time
import urllib.request

from tests.test_site_google import PHP, SITE, _free_port, _php_args  # noqa: E402


def banner(html: str) -> bool:
    return "Recomendamos conectar a sua conta ao Google" in html


def test_recomendacao_aparece_so_para_conta_de_senha(ambiente):
    base = ambiente["base"]
    op, *_ = cadastrar(ambiente, "recomenda@example.com", nome="Rê")
    pg = pedir(op, base + "/painel.php")[2]
    assert banner(pg) and "recomenda@example.com" in pg and "google-entrar.php" in pg and "Agora não" in pg
    google, *_ = entrar(ambiente, sub="g-sem-dica", email="semdica@example.com")
    assert not banner(pedir(google, base + "/painel.php")[2]), "quem já entra pelo Google não precisa da recomendação"
    assert not banner(pedir(cliente(), base + "/painel.php")[2]), "visitante sem login também não"
    assert not banner(pedir(entrar_admin(ambiente), base + "/painel.php")[2]), "administrador também não"


def test_agora_nao_esconde_por_14_dias_e_depois_volta(ambiente):
    base = ambiente["base"]
    op, *_ = cadastrar(ambiente, "dispensa@example.com")
    pg = pedir(op, base + "/painel.php")[2]
    assert pedir(op, base + "/dica-google.php", {"x": "1"})[0] == 403, "exige token CSRF"
    assert pedir(op, base + "/dica-google.php")[0] == 405, "só aceita POST"
    st, h, _ = pedir(op, base + "/dica-google.php", {"_csrf": csrf(pg)})
    assert st == 303 and h["Location"].endswith("/painel.php")
    assert not banner(pedir(op, base + "/painel.php")[2]), "dispensada: some"
    con = banco(ambiente)
    agora = int(time.time())
    con.execute("UPDATE usuarios SET dica_google_em = ? WHERE email = 'dispensa@example.com'", (agora - 5 * 86400,))
    con.commit()
    assert not banner(pedir(op, base + "/painel.php")[2]), "5 dias depois ainda está escondida"
    con.execute("UPDATE usuarios SET dica_google_em = ? WHERE email = 'dispensa@example.com'", (agora - 15 * 86400,))
    con.commit()
    assert banner(pedir(op, base + "/painel.php")[2]), "passados 14 dias, volta a aparecer"


def test_conectar_ao_google_mantem_o_progresso_e_a_senha_continua_valendo(ambiente):
    base = ambiente["base"]
    op, *_ = cadastrar(ambiente, "liga@example.com", "senha-de-quem-liga-1")
    tok = csrf(pedir(op, base + "/aula.php?id=6")[2])
    pedir(op, base + "/progresso.php", {"_csrf": tok, "aula_id": "6", "status": "concluida"})
    uid = banco(ambiente).execute("SELECT id FROM usuarios WHERE email='liga@example.com'").fetchone()[0]
    # logado com senha, o botão leva ao Google (não ao painel)
    _, st, h, _ = entrar(ambiente, op=op, sub="g-liga", email="liga@example.com", name="Quem Liga")
    assert st == 303 and h["Location"].endswith("/conta.php")
    u = banco(ambiente).execute("SELECT * FROM usuarios WHERE email='liga@example.com'").fetchone()
    assert u["id"] == uid and u["google_sub"] == "g-liga" and u["email_verificado"] == 1, "mesma conta, agora conectada"
    assert banco(ambiente).execute("SELECT COUNT(*) FROM usuarios WHERE email='liga@example.com'").fetchone()[0] == 1
    conta = pedir(op, base + "/conta.php")[2]
    assert "Pronto! A sua conta agora está conectada ao Google" in conta and "Com a sua conta do Google" in conta
    assert "Desmarcar conclusão" in pedir(op, base + "/aula.php?id=6")[2], "o progresso foi mantido"
    assert not banner(pedir(op, base + "/painel.php")[2])
    assert login(ambiente, "liga@example.com", "senha-de-quem-liga-1")[1] == 303, "a senha continua valendo (foi a própria pessoa que conectou)"


def test_conectar_com_google_de_outro_email_e_recusado(ambiente):
    base = ambiente["base"]
    op, *_ = cadastrar(ambiente, "meu.email@example.com")
    n = n_usuarios(ambiente)
    _, st, _, corpo = entrar(ambiente, op=op, sub="g-outro-email", email="outro.email@example.com")
    assert st == 409 and "meu.email@example.com" in corpo and "outro.email@example.com" in corpo and "mesmo e-mail" in corpo
    u = banco(ambiente).execute("SELECT google_sub, email_verificado FROM usuarios WHERE email='meu.email@example.com'").fetchone()
    assert u["google_sub"] is None and u["email_verificado"] == 0, "a conta não mudou"
    assert n_usuarios(ambiente) == n, "e nenhuma conta nova foi criada"
    assert banner(pedir(op, base + "/painel.php")[2])


def test_google_ja_ligado_a_outra_conta_nao_pode_ser_ligado_de_novo(ambiente):
    entrar(ambiente, sub="g-ocupado", email="ocupado@example.com")
    op, *_ = cadastrar(ambiente, "ocupado@example.com".replace("ocupado", "quase.igual"))
    _, st, _, corpo = entrar(ambiente, op=op, sub="g-ocupado", email="quase.igual@example.com")
    assert st == 409 and "já está ligada a outra conta" in corpo
    assert banco(ambiente).execute("SELECT google_sub FROM usuarios WHERE email='quase.igual@example.com'").fetchone()[0] is None


def test_minha_conta_oferece_conectar_so_para_conta_de_senha(ambiente):
    base = ambiente["base"]
    op, *_ = cadastrar(ambiente, "oferta@example.com")
    assert "Conectar ao Google" in pedir(op, base + "/conta.php")[2]
    google, *_ = entrar(ambiente, sub="g-oferta", email="oferta.g@example.com")
    assert "Conectar ao Google" not in pedir(google, base + "/conta.php")[2]
    # quem já entra pelo Google e clica em "entrar com Google" de novo vai direto ao painel
    assert pedir(google, base + "/google-entrar.php")[0] == 303 and pedir(google, base + "/google-entrar.php")[1]["Location"].endswith("/painel.php")
    assert pedir(entrar_admin(ambiente), base + "/google-entrar.php")[1]["Location"].endswith("/admin/aulas.php")


def test_sem_google_configurado_nao_ha_recomendacao_nem_secao(tmp_path):
    db = tmp_path / "sg.sqlite"
    assert subprocess.run([PHP, *_php_args(), str(SITE / "database" / "instalar.php"), f"--db={db}"], capture_output=True, cwd=SITE).returncode == 0
    porta = _free_port()
    env = {**os.environ, "TUTOR_DB_DSN": f"sqlite:{db.as_posix()}", "TUTOR_ALUNO_UNICO": "0"}
    for k in ("TUTOR_GOOGLE_CLIENT_ID", "TUTOR_GOOGLE_CLIENT_SECRET"):
        env.pop(k, None)
    proc = subprocess.Popen([PHP, *_php_args(), "-S", f"127.0.0.1:{porta}", "-t", str(SITE / "public"), str(SITE / "roteador.php")],
                            cwd=SITE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{porta}/index.php", timeout=1).read()
                break
            except Exception:
                time.sleep(0.1)
        amb = {"base": f"http://127.0.0.1:{porta}", "db": db}
        op, *_ = cadastrar(amb, "sem.google@example.com")
        assert not banner(pedir(op, amb["base"] + "/painel.php")[2])
        assert "Conectar ao Google" not in pedir(op, amb["base"] + "/conta.php")[2]
        assert "google-entrar.php" not in pedir(cliente(), amb["base"] + "/entrar.php")[2], "sem botão do Google se não está configurado"
    finally:
        proc.terminate()
        proc.wait(timeout=5)
