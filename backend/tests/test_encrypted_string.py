"""
tests/test_encrypted_string.py — ORM round-trip test for EncryptedString TypeDecorator.

Task 2.6 from tasks.md:
  EncryptedString encrypts in process_bind_param and decrypts in process_result_value.
  The value stored in the DB column is ciphertext; the value read back is plaintext.

Uses an ephemeral test table created via Base.metadata.create_all and dropped after the test.
This table is NOT part of any Alembic migration — it exists only for this test.
"""
import pytest
import pytest_asyncio
from sqlalchemy import String, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.security import EncryptedString


# ---------------------------------------------------------------------------
# Ephemeral test model — defined here, never in migrations
# ---------------------------------------------------------------------------

class _TestBase(DeclarativeBase):
    pass


class _PIITestModel(_TestBase):
    """Temporary model used only for EncryptedString round-trip tests."""

    __tablename__ = "test_pii_roundtrip"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sensitive: Mapped[str | None] = mapped_column(EncryptedString, nullable=True)
    label: Mapped[str] = mapped_column(String(50))


# ---------------------------------------------------------------------------
# Fixtures — create and drop the ephemeral table around each test
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def pii_table(test_engine):
    """Create the ephemeral test table, yield, then drop it."""
    async with test_engine.begin() as conn:
        await conn.run_sync(_TestBase.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(_TestBase.metadata.drop_all)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestEncryptedStringTypeDecorator:
    """2.6 — EncryptedString column round-trip via ORM."""

    async def test_value_is_stored_as_ciphertext(self, test_engine, pii_table, settings):
        """The raw value in the database column is ciphertext, not plaintext."""
        from sqlalchemy.ext.asyncio import async_sessionmaker

        SessionLocal = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )
        plaintext = "123456789"  # DNI-like value

        # Write via ORM
        async with SessionLocal() as session:
            obj = _PIITestModel(sensitive=plaintext, label="test")
            session.add(obj)
            await session.commit()
            row_id = obj.id

        # Read raw DB value directly (bypass ORM TypeDecorator)
        async with test_engine.connect() as conn:
            result = await conn.execute(
                text("SELECT sensitive FROM test_pii_roundtrip WHERE id = :id"),
                {"id": row_id},
            )
            raw_value = result.scalar_one()

        assert raw_value != plaintext, "DB column must store ciphertext, not plaintext"
        assert raw_value is not None

        # Cleanup
        async with SessionLocal() as session:
            await session.execute(
                text("DELETE FROM test_pii_roundtrip WHERE id = :id"), {"id": row_id}
            )
            await session.commit()

    async def test_orm_read_returns_plaintext(self, test_engine, pii_table):
        """Reading through the ORM returns the original plaintext."""
        from sqlalchemy import select
        from sqlalchemy.ext.asyncio import async_sessionmaker

        SessionLocal = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )
        plaintext = "CUIL-20123456789-0"

        async with SessionLocal() as session:
            obj = _PIITestModel(sensitive=plaintext, label="cuil")
            session.add(obj)
            await session.commit()
            row_id = obj.id

        # Read through ORM
        async with SessionLocal() as session:
            result = await session.execute(
                select(_PIITestModel).where(_PIITestModel.id == row_id)
            )
            loaded = result.scalar_one()
            assert loaded.sensitive == plaintext

            await session.execute(
                text("DELETE FROM test_pii_roundtrip WHERE id = :id"), {"id": row_id}
            )
            await session.commit()

    async def test_null_value_passes_through(self, test_engine, pii_table):
        """NULL sensitive value is stored and retrieved as None."""
        from sqlalchemy import select
        from sqlalchemy.ext.asyncio import async_sessionmaker

        SessionLocal = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )

        async with SessionLocal() as session:
            obj = _PIITestModel(sensitive=None, label="null_test")
            session.add(obj)
            await session.commit()
            row_id = obj.id

        async with SessionLocal() as session:
            result = await session.execute(
                select(_PIITestModel).where(_PIITestModel.id == row_id)
            )
            loaded = result.scalar_one()
            assert loaded.sensitive is None

            await session.execute(
                text("DELETE FROM test_pii_roundtrip WHERE id = :id"), {"id": row_id}
            )
            await session.commit()

    async def test_two_writes_of_same_value_store_different_ciphertexts(
        self, test_engine, pii_table
    ):
        """Non-determinism: same plaintext written twice stores two different ciphertexts."""
        from sqlalchemy.ext.asyncio import async_sessionmaker

        SessionLocal = async_sessionmaker(
            bind=test_engine, expire_on_commit=False, autoflush=False
        )
        plaintext = "same_cbu_value"

        async with SessionLocal() as session:
            obj1 = _PIITestModel(sensitive=plaintext, label="first")
            obj2 = _PIITestModel(sensitive=plaintext, label="second")
            session.add_all([obj1, obj2])
            await session.commit()
            id1, id2 = obj1.id, obj2.id

        async with test_engine.connect() as conn:
            result = await conn.execute(
                text(
                    "SELECT sensitive FROM test_pii_roundtrip WHERE id IN (:id1, :id2)"
                ),
                {"id1": id1, "id2": id2},
            )
            raw_values = [row[0] for row in result.fetchall()]

        assert len(raw_values) == 2
        assert raw_values[0] != raw_values[1], (
            "Non-deterministic encryption: same plaintext must produce different ciphertexts"
        )

        async with SessionLocal() as session:
            await session.execute(
                text("DELETE FROM test_pii_roundtrip WHERE id IN (:id1, :id2)"),
                {"id1": id1, "id2": id2},
            )
            await session.commit()
