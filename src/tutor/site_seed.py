"""Conteúdo do site de aulas: valida `config/site_conteudo.yaml` e gera a semente do banco PHP.

O site (pasta `site/`) é PHP e tem o seu próprio banco; a fonte única do conteúdo é este projeto:
- áreas, assuntos e vídeos vêm de `config/site_conteudo.yaml` (editável à mão);
- o texto das habilidades de Matemática vem do banco do projeto (`skills`), que o importou da Matriz
  de Referência do Inep (licença: reprodução permitida citando a fonte);
- os títulos das competências da redação vêm de `config/redacao_criterios.yaml` (Cartilha do Inep).

Regras: um vídeo é só o código de 11 caracteres do YouTube (nada é baixado); um vídeo só vira
`revisada: true` quando alguém assistiu e assinou (`revisado_por`); um mesmo vídeo não aparece em dois
lugares; cada assunto pertence a uma única área.
"""
from __future__ import annotations

import datetime
import json
import re
import sqlite3
from pathlib import Path

import yaml

# (slug, nome, sigla da Matriz no banco do projeto; None = sem habilidades importadas)
AREAS = (
    ("linguagens", "Linguagens", "LC"),
    ("matematica", "Matemática", "MT"),
    ("natureza", "Ciências da Natureza", "CN"),
    ("humanas", "Ciências Humanas", "CH"),
    ("redacao", "Redação", None),
)
YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class SiteContentError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


def load_content(path: str | Path) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict) or not isinstance(data.get("areas"), list):
        raise SiteContentError(["o arquivo precisa ter a lista `areas`"])
    return data


def _text(value, field: str, lo: int, hi: int, errors: list[str], where: str) -> str:
    s = value.strip() if isinstance(value, str) else ""
    if not lo <= len(s) <= hi:
        errors.append(f"{where}: `{field}` deve ter de {lo} a {hi} caracteres")
    return s


TEXTO_MIN, TEXTO_MAX = 600, 9000


def read_texto(textos_dir: Path | None, area: str, slug: str, errors: list[str], where: str) -> str | None:
    """Texto de apoio do assunto: `config/site_textos/<area>/<assunto>.md`. Sem pasta, o texto é dispensado (testes)."""
    if textos_dir is None:
        return None
    path = Path(textos_dir) / area / f"{slug}.md"
    if not path.is_file():
        errors.append(f"{where}: falta o texto de apoio em {path.as_posix()}")
        return None
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
    if not TEXTO_MIN <= len(text) <= TEXTO_MAX:
        errors.append(f"{where}: o texto de apoio deve ter de {TEXTO_MIN} a {TEXTO_MAX} caracteres (tem {len(text)})")
    return text


def build_seed(conn: sqlite3.Connection, content: dict, redacao_titles: dict[int, str] | None = None,
               today: datetime.date | None = None, textos_dir: Path | None = None) -> dict:
    """Valida o conteúdo e devolve a semente (dicionário pronto para virar JSON)."""
    errors: list[str] = []
    area_info = {slug: (nome, sigla) for slug, nome, sigla in AREAS}
    skills: dict[tuple[str, str], dict] = {}
    for r in conn.execute("SELECT s.area, s.codigo, s.competencia, s.descricao, src.document, src.locator, src.license"
                          " FROM skills s JOIN sources src ON src.id = s.source_id ORDER BY s.id"):
        skills[(r["area"], r["codigo"])] = dict(r)

    seen_areas: set[str] = set()
    seen_videos: dict[str, str] = {}
    assuntos: list[dict] = []
    aulas: list[dict] = []
    used_skills: dict[tuple[str, str], dict] = {}

    for a_idx, area in enumerate(content.get("areas") or []):
        slug = area.get("slug") if isinstance(area, dict) else None
        if slug not in area_info:
            errors.append(f"área desconhecida: {slug!r} (use {', '.join(area_info)})")
            continue
        if slug in seen_areas:
            errors.append(f"área repetida: {slug}")
        seen_areas.add(slug)
        sigla = area_info[slug][1]
        order_in_area = 0
        seen_assuntos: set[str] = set()
        for s_idx, assunto in enumerate(area.get("assuntos") or [], 1):
            where = f"{slug}/{assunto.get('slug', s_idx)}"
            aslug = assunto.get("slug")
            if not isinstance(aslug, str) or not SLUG.match(aslug):
                errors.append(f"{where}: `slug` inválido (use letras minúsculas, números e hífen)")
                continue
            if aslug in seen_assuntos:
                errors.append(f"{where}: assunto repetido na área")
            seen_assuntos.add(aslug)
            nome = _text(assunto.get("nome"), "nome", 3, 160, errors, where)
            desc = _text(assunto.get("descricao"), "descricao", 10, 500, errors, where)
            texto = read_texto(textos_dir, slug, aslug, errors, where)

            codes = assunto.get("habilidades") or []
            if codes and sigla is None:
                errors.append(f"{where}: a área {slug} não tem habilidades da Matriz importadas")
                codes = []
            for code in codes:
                if (sigla, code) not in skills:
                    errors.append(f"{where}: habilidade {code} não existe no banco do projeto (importe a Matriz)")
                else:
                    used_skills[(sigla, code)] = skills[(sigla, code)]
            refs = assunto.get("competencias_redacao") or []
            if refs and slug != "redacao":
                errors.append(f"{where}: `competencias_redacao` só vale na área redacao")
                refs = []
            ref_items = []
            for n in refs:
                if not isinstance(n, int) or not (redacao_titles and n in redacao_titles):
                    errors.append(f"{where}: competência de redação inválida: {n!r}")
                else:
                    ref_items.append({"numero": n, "titulo": redacao_titles[n]})

            assuntos.append({"area": slug, "slug": aslug, "nome": nome, "descricao": desc, "texto": texto, "ordem": s_idx,
                             "habilidades": list(codes), "competencias_redacao": ref_items})

            lessons = assunto.get("aulas") or []
            if not lessons:
                errors.append(f"{where}: o assunto precisa de pelo menos uma aula")
            for l_idx, aula in enumerate(lessons, 1):
                lw = f"{where}/aula {l_idx}"
                vid = aula.get("youtube")
                if not isinstance(vid, str) or not YT_ID.match(vid):
                    errors.append(f"{lw}: `youtube` deve ser o código de 11 caracteres do vídeo")
                    continue
                if vid in seen_videos:
                    errors.append(f"{lw}: o vídeo {vid} já foi usado em {seen_videos[vid]}")
                seen_videos[vid] = lw
                titulo = _text(aula.get("titulo"), "titulo", 3, 160, errors, lw)
                canal = _text(aula.get("canal"), "canal", 1, 200, errors, lw)
                titulo_video = _text(aula.get("titulo_video"), "titulo_video", 1, 300, errors, lw)
                dur = aula.get("duracao_min")
                if dur is not None and not (isinstance(dur, int) and not isinstance(dur, bool) and 1 <= dur <= 600):
                    errors.append(f"{lw}: `duracao_min` deve ser um inteiro de 1 a 600 (ou ficar vazio)")
                    dur = None
                inicio = aula.get("inicio_seg", 0)
                if not (isinstance(inicio, int) and not isinstance(inicio, bool) and 0 <= inicio <= 86400):
                    errors.append(f"{lw}: `inicio_seg` deve ser um inteiro de 0 a 86400")
                    inicio = 0
                revisada = bool(aula.get("revisada", False))
                if revisada and not str(aula.get("revisado_por") or "").strip():
                    errors.append(f"{lw}: `revisada: true` exige `revisado_por`")
                order_in_area += 1
                aulas.append({"area": slug, "assunto": aslug, "titulo": titulo, "youtube_id": vid, "canal": canal,
                              "titulo_video": titulo_video, "duracao_min": dur, "inicio_seg": inicio,
                              "ordem": order_in_area, "publicada": bool(aula.get("publicada", True)),
                              "revisada": revisada})

    missing = [slug for slug, _, _ in AREAS if slug not in seen_areas]
    if missing:
        errors.append(f"faltam áreas: {', '.join(missing)}")
    if errors:
        raise SiteContentError(errors)

    meta = {}
    if used_skills:
        first = next(iter(used_skills.values()))
        meta["matriz"] = {"documento": first["document"], "endereco": first["locator"], "licenca": first["license"]}
    return {
        "versao": 1,
        "gerado_em": (today or datetime.date.today()).isoformat(),
        "verificado_em": str(content.get("verificado_em") or ""),
        "meta": meta,
        "areas": [{"slug": s, "nome": n, "sigla_matriz": g, "ordem": i} for i, (s, n, g) in enumerate(AREAS, 1)],
        "habilidades": [{"area": k[0], "codigo": k[1], "competencia": v["competencia"], "descricao": v["descricao"]}
                        for k, v in sorted(skills.items(), key=lambda kv: (kv[0][0], int(kv[0][1][1:])))
                        if k[0] == "MT"],
        "assuntos": assuntos,
        "aulas": aulas,
    }


def write_seed(seed: dict, path: str | Path) -> Path:
    out = Path(path)
    out.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out
