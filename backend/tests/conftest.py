"""
Pytest configuration — Phase 2.

Uses PostgreSQL 18 (medrag_test database).

NullPool is required for correctness on Windows with asyncpg:
- pytest-asyncio creates a new event loop per test by default
- asyncpg connections are bound to the event loop that created them
- Pooled connections from a prior loop cannot be reused on a new loop
- NullPool creates a fresh connection per request, avoiding loop mismatch
- asyncio_default_fixture_loop_scope=session (pytest-asyncio 0.24) makes
  all fixtures and tests share a single loop — combined with NullPool this
  gives correct, reliable test execution
"""

import os
import tempfile
import pytest
import pytest_asyncio
from pathlib import Path
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

# ── Environment ───────────────────────────────────────────────────────────────
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:Ramadevi%40987@127.0.0.1:5433/medrag_test"

os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["LLM_API_KEY"] = "test-key"
os.environ["MAX_UPLOAD_SIZE_MB"] = "1"

_UPLOAD_TMP = tempfile.mkdtemp(prefix="medrag_test_uploads_")
os.environ["UPLOAD_DIR"] = _UPLOAD_TMP

# ── Engine with NullPool ──────────────────────────────────────────────────────
# NullPool: each database operation opens and closes its own connection.
# This avoids the asyncpg "Future attached to a different loop" error that
# occurs when a pooled connection (bound to loop A) is reused on loop B.
_test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    poolclass=NullPool,
)
_TestSessionLocal = async_sessionmaker(
    bind=_test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

# ── Patch app.db.session before importing the app ────────────────────────────
import app.db.session as _db_session_mod           # noqa: E402
_db_session_mod.engine = _test_engine
_db_session_mod.AsyncSessionLocal = _TestSessionLocal

import app.services.storage as _storage_mod        # noqa: E402
from app.services.storage import LocalStorageService  # noqa: E402
_storage_mod._storage_instance = LocalStorageService(_UPLOAD_TMP)

from app.main import app                            # noqa: E402
from app.db.base import Base                        # noqa: E402


# ─────────────────────────────────────────────────────────────────────────────
# Session-scoped DB setup
# ─────────────────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="session")
async def setup_database():
    """
    Drop + recreate all tables once per session.

    First terminates any idle/stuck connections from prior interrupted runs
    that would block DROP TABLE statements.
    """
    from sqlalchemy import text

    # Kill any lingering connections from prior test runs so DROP TABLE doesn't block
    kill_engine = create_async_engine(
        TEST_DATABASE_URL, echo=False, poolclass=NullPool
    )
    async with kill_engine.connect() as conn:
        await conn.execute(text(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = current_database() AND pid <> pg_backend_pid()"
        ))
        await conn.commit()
    await kill_engine.dispose()

    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    # No engine.dispose() — avoids Windows/asyncpg hang on subsequent runs


# ─────────────────────────────────────────────────────────────────────────────
# Per-test HTTP client
# ─────────────────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(setup_database):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def upload_dir() -> Path:
    return Path(_UPLOAD_TMP)


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    return (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
        b"xref\n0 1\n0000000000 65535 f\n"
        b"trailer\n<< /Size 1 >>\nstartxref\n9\n%%EOF"
    )


@pytest.fixture
def sample_txt_bytes() -> bytes:
    return b"This is a test medical document.\nIt contains sample text for testing."


@pytest.fixture
def sample_docx_bytes() -> bytes:
    return b"PK\x03\x04" + b"\x00" * 100


@pytest.fixture
def large_file_bytes() -> bytes:
    return b"x" * (2 * 1024 * 1024)
