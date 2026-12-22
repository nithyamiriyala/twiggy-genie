"""Unit tests for safe DATABASE_URL normalization and metadata redaction."""

from urllib.parse import parse_qs, urlsplit

import pytest

from app.db.session import (
    describe_database_target,
    is_placeholder_database_url,
    normalize_database_url,
)


def test_placeholder_detection() -> None:
    assert is_placeholder_database_url("") is True
    assert (
        is_placeholder_database_url(
            "postgresql+psycopg://postgres.PROJECT_REF:PASSWORD@POOLER_HOST:5432/postgres?sslmode=require"
        )
        is True
    )
    assert (
        is_placeholder_database_url(
            "postgresql+psycopg://postgres.abcd1234:myrealpass@aws-0-eu-west-1.pooler.supabase.com:5432/postgres?sslmode=require"
        )
        is False
    )


def test_normalizes_scheme_and_adds_sslmode() -> None:
    raw = "postgresql://postgres.abcd1234:simplepass@aws-0-eu-west-1.pooler.supabase.com:5432/postgres"
    normalized = normalize_database_url(raw)
    assert normalized.startswith("postgresql+psycopg://")
    parsed = urlsplit(normalized)
    assert parse_qs(parsed.query)["sslmode"] == ["require"]


def test_encodes_special_characters_in_password() -> None:
    raw = "postgresql://postgres.abcd1234:p@ss:w/rd#1?%20&x=y@aws-0-eu-west-1.pooler.supabase.com:5432/postgres"
    normalized = normalize_database_url(raw)
    assert normalized.startswith("postgresql+psycopg://postgres.abcd1234:")
    parsed = urlsplit(normalized)
    assert parsed.hostname == "aws-0-eu-west-1.pooler.supabase.com"
    assert parsed.port == 5432
    assert parsed.path == "/postgres"
    assert parsed.password == "p%40ss%3Aw%2Frd%231%3F%20%26x%3Dy"
    assert parse_qs(parsed.query)["sslmode"] == ["require"]


def test_encode_is_idempotent_for_already_encoded_password() -> None:
    raw = "postgresql+psycopg://postgres.abcd1234:p%40ss%23word@aws-0-eu-west-1.pooler.supabase.com:5432/postgres?sslmode=require"
    normalized = normalize_database_url(raw)
    assert normalized == raw


def test_describe_database_target_never_exposes_secrets() -> None:
    raw = "postgresql+psycopg://postgres.secretref:super_secret_pw@aws-0-eu-west-1.pooler.supabase.com:5432/postgres?sslmode=require"
    meta = describe_database_target(raw)
    text = str(meta)
    assert meta["configured"] is True
    assert meta["uses_supabase_pooler"] is True
    assert meta["port"] == 5432
    assert meta["sslmode"] == "require"
    assert "super_secret_pw" not in text
    assert "secretref" not in text
    assert "aws-0-eu-west-1" not in text


def test_invalid_url_does_not_leak_password() -> None:
    bad = "not-a-valid-url-super_secret_pw"
    with pytest.raises(ValueError) as exc_info:
        normalize_database_url(bad)
    assert "super_secret_pw" not in str(exc_info.value)
