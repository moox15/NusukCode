from app.database import normalize_database_url


def test_normalize_postgres_url_uses_psycopg_driver():
    assert normalize_database_url("postgres://user:pass@host:5432/db") == (
        "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert normalize_database_url("postgresql://user:pass@host:5432/db") == (
        "postgresql+psycopg://user:pass@host:5432/db"
    )


def test_normalize_database_url_keeps_sqlite_unchanged():
    assert normalize_database_url("sqlite:///./nusukcode.db") == "sqlite:///./nusukcode.db"
