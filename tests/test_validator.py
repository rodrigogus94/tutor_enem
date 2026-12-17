"""Testes do validador de fonte (regra 1: sem fonte, não entra)."""
import copy

import pytest

from tutor.ingest.validator import (
    SourceValidationError,
    ensure_valid_generated_meta,
    ensure_valid_source,
    validate_generated_meta,
    validate_source,
)

HASH = "a" * 64

VALID_SOURCE = {
    "document": "Matriz de Referência do Enem",
    "locator": "https://download.inep.gov.br/enem/outros_documentos/enem_matriz_de_referencia_v1.pdf",
    "year": 2012,
    "license": "CC BY-ND 3.0 (a confirmar)",
    "accessed_at": "2026-12-17",
    "file_hash": HASH,
}

VALID_GENERATED = {
    "model": "modelo-exemplo",
    "generated_at": "2026-12-17",
    "snippets_used": ["trecho 1"],
    "reviewed": False,
}


def test_valid_source_has_no_errors():
    assert validate_source(VALID_SOURCE) == []


@pytest.mark.parametrize(
    "field", ["document", "locator", "year", "license", "accessed_at", "file_hash"]
)
def test_missing_required_field_is_blocked(field):
    rec = copy.deepcopy(VALID_SOURCE)
    del rec[field]
    errors = validate_source(rec)
    assert errors and any(field in e for e in errors)


@pytest.mark.parametrize("field", ["document", "locator", "license"])
def test_blank_text_field_is_blocked(field):
    rec = copy.deepcopy(VALID_SOURCE)
    rec[field] = "   "
    assert any(field in e for e in validate_source(rec))


@pytest.mark.parametrize("bad", ["abc", "a" * 63, "g" * 64, "", None])
def test_bad_hash_is_blocked(bad):
    rec = {**VALID_SOURCE, "file_hash": bad}
    assert any("file_hash" in e for e in validate_source(rec))


@pytest.mark.parametrize("bad", [1800, 2200, "2012", None, True])
def test_bad_year_is_blocked(bad):
    rec = {**VALID_SOURCE, "year": bad}
    assert any("year" in e for e in validate_source(rec))


@pytest.mark.parametrize("bad", ["17/12/2026", "2026-13-01", "ontem", ""])
def test_bad_access_date_is_blocked(bad):
    rec = {**VALID_SOURCE, "accessed_at": bad}
    assert any("accessed_at" in e for e in validate_source(rec))


def test_ensure_valid_source_raises_with_all_errors():
    with pytest.raises(SourceValidationError) as exc:
        ensure_valid_source({"document": "x"})
    assert len(exc.value.errors) >= 5


def test_non_dict_is_blocked():
    assert validate_source(None)  # type: ignore[arg-type]


def test_valid_generated_meta():
    assert validate_generated_meta(VALID_GENERATED) == []


@pytest.mark.parametrize("field", ["model", "generated_at", "snippets_used", "reviewed"])
def test_generated_missing_field_is_blocked(field):
    rec = copy.deepcopy(VALID_GENERATED)
    del rec[field]
    assert any(field in e for e in validate_generated_meta(rec))


def test_generated_empty_snippets_is_blocked():
    rec = {**VALID_GENERATED, "snippets_used": []}
    assert any("snippets_used" in e for e in validate_generated_meta(rec))


def test_ensure_valid_generated_meta_raises():
    with pytest.raises(SourceValidationError):
        ensure_valid_generated_meta({})
