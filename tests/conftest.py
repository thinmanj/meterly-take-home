import os
import uuid

os.environ["METERLY_DB_PATH"] = "meterly_test.db"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app import db as db_module
from app.main import app


@pytest_asyncio.fixture(autouse=True)
async def clean_db():
    await db_module.reset_db()
    yield
    if os.path.exists(db_module.DB_PATH):
        try:
            os.remove(db_module.DB_PATH)
        except PermissionError:
            pass


@pytest_asyncio.fixture
async def db():
    conn = await db_module.get_db()
    yield conn
    await conn.close()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def make_account(db, name="Acme Corp") -> str:
    account_id = str(uuid.uuid4())
    await db.execute("INSERT INTO accounts (id, name) VALUES (?, ?)", (account_id, name))
    await db.commit()
    return account_id
