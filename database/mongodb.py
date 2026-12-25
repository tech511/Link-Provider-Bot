# database/mongodb.py
"""One shared Motor client."""
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient

_client = None
_db = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def connect(uri: str, db_name: str) -> None:
    global _client, _db
    client = AsyncIOMotorClient(uri, tz_aware=True, serverSelectionTimeoutMS=10000)
    await client.admin.command("ping")
    _client, _db = client, client[db_name]
    await create_indexes()


def db():
    if _db is None:
        raise RuntimeError("Database is not connected.")
    return _db


async def create_indexes() -> None:
    d = db()
    await d.user_info.create_index("user_id", unique=True)
    await d.ban_user.create_index("user_id", unique=True)
    await d.link_info.create_index("token", unique=True)
    await d.link_info.create_index("channel_id", unique=True)
    await d.link_users.create_index([("token", 1), ("user_id", 1)], unique=True)


def close() -> None:
    if _client is not None:
        _client.close()
