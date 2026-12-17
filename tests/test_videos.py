"""Catálogo de vídeos: só link e minutagem, curado por pessoa."""
from datetime import date

import pytest

from tutor import db
from tutor.knowledge.videos import VideoCatalogError, load_videos, video_link

SOURCE = {"document": "Matriz (teste)", "locator": "p. 13", "year": 2026,
          "license": "reprodução permitida citando a fonte", "accessed_at": "2026-12-17",
          "file_hash": "a" * 64}


def entry(**kw):
    base = {"titulo": "Porcentagem", "canal": "UNIVESP", "url": "https://www.youtube.com/watch?v=aM0WcERZZ44",
            "inicio_s": 30, "fim_s": 400, "habilidades": ["H1"], "licenca": "YouTube padrão; só link",
            "acessado_em": "2026-12-17"}
    return {**base, **kw}


@pytest.fixture()
def conn():
    c = db.connect(":memory:")
    db.init_db(c)
    sid = db.add_source(c, SOURCE)
    for code in ("H1", "H2"):
        db.add_skill(c, {"area": "MT", "competencia": 1, "codigo": code, "descricao": code}, sid)
    return c


def test_valid_catalog_is_loaded_with_source_and_one_row_per_skill(conn):
    n = load_videos(conn, {"revisado_por": "Rodrigo", "videos": [entry(habilidades=["H1", "H2"])]}, "MT")
    assert n == 2
    row = conn.execute("SELECT v.*, s.license, s.document FROM videos v JOIN sources s ON s.id=v.source_id").fetchone()
    assert row["inicio_s"] == 30 and row["fim_s"] == 400 and "Rodrigo" in row["document"]
    assert "só link" in row["license"]


def test_catalog_without_reviewer_is_refused(conn):
    with pytest.raises(VideoCatalogError, match="revisado_por"):
        load_videos(conn, {"revisado_por": "", "videos": [entry()]}, "MT")


@pytest.mark.parametrize("bad", [
    {"inicio_s": 400, "fim_s": 30}, {"inicio_s": None}, {"fim_s": "10:00"},
    {"url": "http://exemplo.com/v"}, {"habilidades": []}, {"habilidades": ["H99"]},
    {"licenca": ""}, {"titulo": " "},
])
def test_invalid_entries_are_refused_and_nothing_is_saved(conn, bad):
    with pytest.raises(VideoCatalogError):
        load_videos(conn, {"revisado_por": "R", "videos": [entry(), entry(**bad)]}, "MT")
    assert conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 0


def test_reload_replaces_instead_of_duplicating(conn):
    data = {"revisado_por": "R", "videos": [entry()]}
    load_videos(conn, data, "MT"); load_videos(conn, data, "MT")
    assert conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM sources WHERE locator LIKE '%aM0WcERZZ44'").fetchone()[0] == 1


def test_empty_template_in_repo_is_refused_until_the_user_curates():
    import yaml
    from pathlib import Path
    data = yaml.safe_load((Path(__file__).resolve().parent.parent / "config" / "videos_mt.yaml").read_text(encoding="utf-8"))
    c = db.connect(":memory:"); db.init_db(c)
    with pytest.raises(VideoCatalogError):
        load_videos(c, data, "MT")


def test_video_link_adds_start_time_only_for_youtube():
    assert video_link("https://www.youtube.com/watch?v=x", 90) == "https://www.youtube.com/watch?v=x&t=90"
    assert video_link("https://youtu.be/x", 90) == "https://youtu.be/x?t=90"
    assert video_link("https://exemplo.org/v", 90) == "https://exemplo.org/v"
