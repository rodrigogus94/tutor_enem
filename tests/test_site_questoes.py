"""Prática de questões do Enem dentro do site (D47): carga, escolha, resposta, gabarito só depois, histórico por conta e exclusão.

Usa um arquivo de questões pequeno e as habilidades reais do mapa assunto -> habilidades (config/pratica_assuntos.yaml).
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import time
import urllib.request

import pytest

from tests.test_site_conteudo import PHP, SITE, _cliente, _csrf, _free_port, _pedir, _php_args, _rodar

pytestmark = pytest.mark.skipif(PHP is None or not (SITE / "database" / "semente.json").exists(), reason="PHP ou a semente do site não estão disponíveis")

# funcao-2grau -> MT-H19, MT-H20, MT-H21 ; interpretacao-textos -> LC-H18, LC-H22, LC-H23, LC-H24
HAB = [("MT-H19", "MT", "H19", 5), ("MT-H20", "MT", "H20", 5), ("LC-H18", "LC", "H18", 6)]
GAB = "ABCDE"


def _dados():
    qs, i = [], 0
    for chave, area, _cod, comp in HAB:
        for k in range(3 if area == "MT" else 4):
            i += 1
            qs.append({"id": 1000 + i, "area": area, "ano": 2022, "numero": i, "gabarito": GAB[i % 5], "habilidade": chave,
                       "imagem": f"2022_{area}_{i}.webp", "link_prova": "https://download.inep.gov.br/enem/provas_e_gabaritos/2022_PV_impresso_D1_CD1.pdf"})
    return {"versao": 1, "habilidades": [{"chave": c, "area": a, "codigo": cod, "competencia": comp, "descricao": f"Habilidade {c} de teste"} for c, a, cod, comp in HAB],
            "questoes": qs}


def _servidor(tmp_path_factory, nome, **env_extra):
    pasta = tmp_path_factory.mktemp(nome)
    arq = pasta / "questoes.json"
    arq.write_text(json.dumps(_dados()), encoding="utf-8")
    db = pasta / "q.sqlite"
    r = _rodar("instalar.php", f"--db={db}", "--email=chefe@example.com", f"--questoes={arq}")
    assert r.returncode == 0 and "Questões do Enem: 10" in r.stdout, r.stderr + r.stdout
    porta = _free_port()
    env = {**os.environ, "TUTOR_DB_DSN": f"sqlite:{db.as_posix()}", **env_extra}
    proc = subprocess.Popen([PHP, *_php_args(), "-S", f"127.0.0.1:{porta}", "-t", str(SITE / "public"), str(SITE / "roteador.php")],
                            cwd=SITE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{porta}"
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/index.php", timeout=1).read()
            break
        except Exception:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("o servidor PHP não subiu")
    return {"base": base, "db": db, "arq": arq, "proc": proc}


@pytest.fixture(scope="module")
def publico(tmp_path_factory):
    s = _servidor(tmp_path_factory, "qpub", TUTOR_ALUNO_UNICO="0")
    yield s
    s["proc"].terminate()
    s["proc"].wait(timeout=5)


@pytest.fixture(scope="module")
def local(tmp_path_factory):
    s = _servidor(tmp_path_factory, "qloc", TUTOR_QUESTOES="interno")
    yield s
    s["proc"].terminate()
    s["proc"].wait(timeout=5)


def _aluno(s, email):
    op = _cliente()
    tok = _csrf(_pedir(op, s["base"] + "/cadastrar.php")[2])
    st, *_ = _pedir(op, s["base"] + "/cadastrar.php", {"_csrf": tok, "nome": "", "email": email, "senha": "uma-senha-boa-123", "senha2": "uma-senha-boa-123"})
    assert st == 303
    return op


def _db(s):
    con = sqlite3.connect(s["db"])
    con.row_factory = sqlite3.Row
    return con


def _aula_do_assunto(s, slug):
    return _db(s).execute("SELECT a.id FROM aulas a JOIN assuntos x ON x.id = a.assunto_id WHERE x.slug = ? AND a.publicada = 1 ORDER BY a.id LIMIT 1", (slug,)).fetchone()[0]


def _comecar(op, s, query="assunto=matematica/funcao-2grau&n=5"):
    st, h, _ = _pedir(op, f"{s['base']}/praticar.php?{query}")
    assert st == 303 and h["Location"].endswith("/praticar.php"), (st, h)
    return _pedir(op, s["base"] + "/praticar.php")[2]


def _responder(op, s, html, letra):
    q = int(re.search(r'name="questao" value="(\d+)"', html).group(1))
    return _pedir(op, s["base"] + "/praticar.php", {"_csrf": _csrf(html), "acao": "responder", "questao": q, "marcada": letra}), q


def _proxima(op, s, html):
    return _pedir(op, s["base"] + "/praticar.php", {"_csrf": _csrf(html), "acao": "proxima"})


# ------------------------------------------------------------------ carga
def test_carga_e_idempotente_e_nao_apaga_respostas(publico):
    con = _db(publico)
    assert con.execute("SELECT COUNT(*) FROM questoes").fetchone()[0] == 10 and con.execute("SELECT COUNT(*) FROM matriz_habilidades").fetchone()[0] == 3
    con.execute("INSERT INTO respostas_questoes (usuario_id, questao_id, marcada, acertou, criado_em) VALUES (0, 1001, 'A', 0, 1)")
    con.commit()
    r = _rodar("carregar-questoes.php", f"--db={publico['db']}", f"--arquivo={publico['arq']}")
    assert r.returncode == 0 and "Questões carregadas: 10" in r.stdout, r.stderr
    assert con.execute("SELECT COUNT(*) FROM questoes").fetchone()[0] == 10 and con.execute("SELECT COUNT(*) FROM respostas_questoes").fetchone()[0] == 1
    con.execute("DELETE FROM respostas_questoes")
    con.commit()
    con.close()


def test_arquivo_invalido_nao_muda_nada_e_sem_arquivo_so_avisa(publico, tmp_path):
    ruim = _dados()
    ruim["questoes"][3]["gabarito"] = "Z"
    arq = tmp_path / "ruim.json"
    arq.write_text(json.dumps(ruim), encoding="utf-8")
    r = _rodar("carregar-questoes.php", f"--db={publico['db']}", f"--arquivo={arq}")
    assert r.returncode == 1 and "questão inválida" in r.stderr
    sem = _rodar("carregar-questoes.php", f"--db={publico['db']}", f"--arquivo={tmp_path / 'nao-existe.json'}")
    assert sem.returncode == 0 and "Sem questões para carregar" in sem.stdout
    traversal = _dados()
    traversal["questoes"][0]["imagem"] = "../../config.php"
    arq2 = tmp_path / "t.json"
    arq2.write_text(json.dumps(traversal), encoding="utf-8")
    assert _rodar("carregar-questoes.php", f"--db={publico['db']}", f"--arquivo={arq2}").returncode == 1


def test_migrar_cria_as_tabelas_de_um_banco_antigo(tmp_path):
    db = tmp_path / "antigo.sqlite"
    assert _rodar("instalar.php", f"--db={db}", "--email=a@example.com").returncode == 0
    con = sqlite3.connect(db)
    for t in ("respostas_questoes", "questoes", "matriz_habilidades"):
        con.execute(f"DROP TABLE {t}")
    con.commit()
    con.close()
    r = _rodar("migrar.php", f"--db={db}")
    assert r.returncode == 0 and "tabelas de questões" in r.stdout
    assert "tabelas de questões" not in _rodar("migrar.php", f"--db={db}").stdout          # segunda vez: nada a fazer
    assert _rodar("carregar-questoes.php", f"--db={db}", f"--arquivo={ _dados_arquivo(tmp_path) }").returncode == 0


def _dados_arquivo(tmp_path):
    arq = tmp_path / "ok.json"
    arq.write_text(json.dumps(_dados()), encoding="utf-8")
    return arq


# ------------------------------------------------------------------ visitante e conta
def test_visitante_ve_a_pagina_mas_precisa_de_conta_para_praticar(publico):
    base = publico["base"]
    st, _, html = _pedir(_cliente(), base + "/questoes.php")
    assert st == 200 and "entre na sua conta" in html and 'name="areas[]"' in html
    _, _, prat = _pedir(_cliente(), base + "/praticar.php?assunto=matematica/funcao-2grau&n=5")
    assert "entre na sua conta" in prat and "pratica__imagem" not in prat
    _, _, aula = _pedir(_cliente(), f"{base}/aula.php?id={_aula_do_assunto(publico, 'funcao-2grau')}")
    assert "aula__fixar" in aula and "praticar.php?assunto=matematica%2Ffuncao-2grau" in aula


def test_pratica_completa_com_gabarito_so_depois_de_responder(publico):
    op = _aluno(publico, "pratica1@example.com")
    html = _comecar(op, publico)
    assert "Praticando: Funções do 2º grau" in html and "Questão 1 de 5" in html and html.count('data-letra="') == 5
    assert "gabarito" not in html.lower() and "Correto" not in html                      # o gabarito não vai na página antes da resposta
    assert re.search(r'src="/assets/questoes/2022_MT_\d+\.webp"', html)
    # CSRF e questão trocada
    assert _pedir(op, publico["base"] + "/praticar.php", {"acao": "responder", "questao": 1001, "marcada": "A"})[0] == 403
    q = int(re.search(r'name="questao" value="(\d+)"', html).group(1))
    outra = _pedir(op, publico["base"] + "/praticar.php", {"_csrf": _csrf(html), "acao": "responder", "questao": q + 1, "marcada": "A"})
    assert outra[0] == 303 and _db(publico).execute("SELECT COUNT(*) FROM respostas_questoes WHERE usuario_id > 0").fetchone()[0] == 0
    # responde as 5 (a primeira certa; as outras erradas) e confere o histórico
    certas = 0
    for k in range(5):
        pagina = _pedir(op, publico["base"] + "/praticar.php")[2]
        gab = _db(publico).execute("SELECT gabarito FROM questoes WHERE id = ?", (int(re.search(r'name="questao" value="(\d+)"', pagina).group(1)),)).fetchone()[0]
        letra = gab if k == 0 else next(x for x in GAB if x != gab)
        (_st, _h, _), qid = _responder(op, publico, pagina, letra)
        pos = _pedir(op, publico["base"] + "/praticar.php")[2]
        assert ("Correto!" in pos) == (k == 0) and f"O gabarito é <strong>{gab}</strong>" in pos and "inep.gov.br" in pos
        _pedir(op, publico["base"] + "/praticar.php", {"_csrf": _csrf(pos), "acao": "responder", "questao": qid, "marcada": "A"})   # responder de novo a mesma questão não duplica (conferido abaixo)
        certas += k == 0
        _proxima(op, publico, pos)
    final = _pedir(op, publico["base"] + "/praticar.php")[2]
    assert "Prática concluída" in final and "1 de 5" in final and "20%" in final
    con = _db(publico)
    uid = con.execute("SELECT id FROM usuarios WHERE email = 'pratica1@example.com'").fetchone()[0]
    assert con.execute("SELECT COUNT(*), SUM(acertou) FROM respostas_questoes WHERE usuario_id = ?", (uid,)).fetchone()[:] == (5, 1)
    assert "5 questões respondidas, 20% de acertos" in _pedir(op, publico["base"] + "/questoes.php")[2]


def test_proxima_rodada_comeca_pelo_que_nunca_foi_feito_depois_o_que_errou(publico):
    op = _aluno(publico, "pratica2@example.com")
    _comecar(op, publico, "assunto=matematica/funcao-2grau&n=5")                 # 6 questões novas disponíveis; 5 entram
    feitas = []
    for _ in range(5):
        pagina = _pedir(op, publico["base"] + "/praticar.php")[2]
        (_s, _h, _), qid = _responder(op, publico, pagina, "A")                  # "A" acerta umas e erra outras
        feitas.append(qid)
        _proxima(op, publico, _pedir(op, publico["base"] + "/praticar.php")[2])
    assert len(set(feitas)) == 5
    con = _db(publico)
    ids = {r[0] for r in con.execute("SELECT id FROM questoes WHERE habilidade IN ('MT-H19','MT-H20','MT-H21')")}
    restante = (ids - set(feitas)).pop()
    uid = con.execute("SELECT id FROM usuarios WHERE email = 'pratica2@example.com'").fetchone()[0]
    ultima = {r[0]: (r[1], r[2], r[0]) for r in con.execute("SELECT questao_id, acertou, criado_em FROM respostas_questoes WHERE usuario_id = ? ORDER BY id", (uid,))}
    esperado = [restante] + sorted(feitas, key=lambda q: (ultima[q][0], ultima[q][1], q))[:4]       # nova primeiro; depois as erradas, as mais antigas antes
    _comecar(op, publico, "assunto=matematica/funcao-2grau&n=5")
    vistas = []
    for _ in range(5):
        pagina = _pedir(op, publico["base"] + "/praticar.php")[2]
        (_s, _h, _), qid = _responder(op, publico, pagina, "A")
        vistas.append(qid)
        _proxima(op, publico, _pedir(op, publico["base"] + "/praticar.php")[2])
    assert vistas == esperado


def test_voltar_e_proxima_so_aceitam_caminhos_do_site(publico):
    op = _aluno(publico, "pratica3@example.com")
    html = _comecar(op, publico, "assunto=linguagens/interpretacao-textos&n=5&voltar=//evil.example/x&proxima=https://evil.example/")
    n = int(re.search(r"Questão 1 de (\d+)", html).group(1))
    assert n == 4                                                                      # só há 4 questões de Linguagens no arquivo de teste
    for _ in range(n):
        pagina = _pedir(op, publico["base"] + "/praticar.php")[2]
        _responder(op, publico, pagina, "A")
        _proxima(op, publico, _pedir(op, publico["base"] + "/praticar.php")[2])
    final = _pedir(op, publico["base"] + "/praticar.php")[2]
    assert "Prática concluída" in final and "evil" not in final and "Voltar à aula" not in final
    ok = _comecar(op, publico, "assunto=linguagens/interpretacao-textos&n=5&voltar=/aula.php%3Fid%3D3&proxima=/aula.php%3Fid%3D4")
    assert "Questão 1 de" in ok


def test_pedidos_invalidos_e_sair(publico):
    op = _aluno(publico, "pratica4@example.com")
    for q in ("assunto=redacao/competencias", "assunto=xx/yy", "assunto=../../etc/passwd", "areas[]=ZZ&assunto=matematica/nao-existe"):
        st, h, _ = _pedir(op, f"{publico['base']}/praticar.php?{q}")
        assert st == 303 and h["Location"].endswith("/questoes.php"), q
    html = _comecar(op, publico, "areas[]=MT&areas[]=LC&n=10")                         # áreas: alterna entre as duas
    assert "Praticando: Matemática, Linguagens" in html
    tok = _csrf(html)
    assert _pedir(op, publico["base"] + "/praticar.php", {"_csrf": tok, "acao": "sair"})[1]["Location"].endswith("/questoes.php")
    assert _pedir(op, publico["base"] + "/praticar.php")[1]["Location"].endswith("/questoes.php")          # sem rodada, volta à escolha


def test_excluir_a_conta_apaga_as_respostas(publico):
    op = _aluno(publico, "pratica5@example.com")
    html = _comecar(op, publico)
    _responder(op, publico, html, "A")
    con = _db(publico)
    uid = con.execute("SELECT id FROM usuarios WHERE email = 'pratica5@example.com'").fetchone()[0]
    assert con.execute("SELECT COUNT(*) FROM respostas_questoes WHERE usuario_id = ?", (uid,)).fetchone()[0] == 1
    pg = _pedir(op, publico["base"] + "/conta.php")[2]
    assert _pedir(op, publico["base"] + "/conta.php", {"_csrf": _csrf(pg), "acao": "excluir", "confirmo": "1"})[0] == 303
    assert con.execute("SELECT COUNT(*) FROM respostas_questoes WHERE usuario_id = ?", (uid,)).fetchone()[0] == 0
    assert "Respostas das questões" in _pedir(_cliente(), publico["base"] + "/privacidade.php")[2]


# ------------------------------------------------------------------ uso local, sem login
def test_modo_interno_local_funciona_sem_conta_e_aparece_no_menu(local):
    op = _cliente()
    _, _, html = _pedir(op, local["base"] + "/questoes.php")
    lateral = html[html.index('class="app__lateral"'):html.index("</nav>", html.index('class="app__lateral"'))]
    assert ">Questões<" in lateral and "entre na sua conta" not in html
    pagina = _comecar(op, local, "areas[]=LC&n=5")
    assert "Praticando: Linguagens" in pagina
    (_s, _h, _), _q = _responder(op, local, pagina, "A")
    assert _db(local).execute("SELECT COUNT(*) FROM respostas_questoes WHERE usuario_id = 0").fetchone()[0] == 1          # aluno local = 0
    _, _, aula = _pedir(_cliente(), f"{local['base']}/aula.php?id={_aula_do_assunto(local, 'funcao-2grau')}")
    assert "Responder 5 questões sobre este assunto" in aula and "/praticar.php?assunto=" in aula and "127.0.0.1:8000" not in aula
