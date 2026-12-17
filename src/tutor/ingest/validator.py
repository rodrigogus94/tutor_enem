"""Validador de fonte: bloqueia qualquer registro sem os campos de origem.

Regra inegociável 1: sem fonte, não entra. As funções `validate_*` devolvem a
lista de erros (vazia = válido); as funções `ensure_*` levantam exceção.
"""
from __future__ import annotations

import re
from datetime import date

SOURCE_TEXT_FIELDS = ("document", "locator", "license")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
MIN_YEAR, MAX_YEAR = 1990, 2100


class SourceValidationError(ValueError):
    """Registro sem fonte completa ou com campos inválidos."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def _is_blank(value: object) -> bool:
    return not isinstance(value, str) or not value.strip()


def validate_source(rec: dict) -> list[str]:
    """Campos exigidos: document, locator (página ou URL), year, license,
    accessed_at (AAAA-MM-DD) e file_hash (sha256 em hexadecimal)."""
    if not isinstance(rec, dict):
        return ["registro de fonte deve ser um dicionário"]
    errors: list[str] = []
    for field in SOURCE_TEXT_FIELDS:
        if field not in rec:
            errors.append(f"campo obrigatório ausente: {field}")
        elif _is_blank(rec[field]):
            errors.append(f"campo vazio: {field}")

    year = rec.get("year")
    if "year" not in rec:
        errors.append("campo obrigatório ausente: year")
    elif isinstance(year, bool) or not isinstance(year, int) or not MIN_YEAR <= year <= MAX_YEAR:
        errors.append(f"year inválido: {year!r}")

    accessed = rec.get("accessed_at")
    if "accessed_at" not in rec:
        errors.append("campo obrigatório ausente: accessed_at")
    else:
        try:
            date.fromisoformat(accessed)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            errors.append(f"accessed_at inválido (use AAAA-MM-DD): {accessed!r}")

    file_hash = rec.get("file_hash")
    if "file_hash" not in rec:
        errors.append("campo obrigatório ausente: file_hash")
    elif not isinstance(file_hash, str) or not HASH_RE.match(file_hash):
        errors.append("file_hash inválido (esperado sha256 com 64 caracteres hexadecimais)")
    return errors


def validate_generated_meta(rec: dict) -> list[str]:
    """Texto gerado guarda também modelo, data, trechos usados e status de revisão."""
    if not isinstance(rec, dict):
        return ["metadados de geração devem ser um dicionário"]
    errors: list[str] = []
    for field in ("model", "generated_at"):
        if field not in rec:
            errors.append(f"campo obrigatório ausente: {field}")
        elif _is_blank(rec[field]):
            errors.append(f"campo vazio: {field}")
    if "generated_at" in rec and not _is_blank(rec["generated_at"]):
        try:
            date.fromisoformat(rec["generated_at"])
        except ValueError:
            errors.append(f"generated_at inválido (use AAAA-MM-DD): {rec['generated_at']!r}")
    snippets = rec.get("snippets_used")
    if "snippets_used" not in rec:
        errors.append("campo obrigatório ausente: snippets_used")
    elif not isinstance(snippets, list) or not snippets:
        errors.append("snippets_used deve ser uma lista não vazia (geração sem base é proibida)")
    if "reviewed" not in rec:
        errors.append("campo obrigatório ausente: reviewed")
    elif not isinstance(rec["reviewed"], bool):
        errors.append("reviewed deve ser verdadeiro ou falso")
    return errors


def ensure_valid_source(rec: dict) -> None:
    errors = validate_source(rec)
    if errors:
        raise SourceValidationError(errors)


def ensure_valid_generated_meta(rec: dict) -> None:
    errors = validate_generated_meta(rec)
    if errors:
        raise SourceValidationError(errors)
