# database/link_info.py
"""Main (fixed) links. `members` counts the different users who used a link."""
import secrets

from pymongo.errors import DuplicateKeyError

from database.mongodb import db, utcnow


async def create_link(channel_id: int, title: str, bot_username: str, created_by: int):
    """Return (document, created). One fixed link per channel."""
    existing = await db().link_info.find_one({"channel_id": channel_id})
    if existing:
        return existing, False
    token = "L_" + secrets.token_urlsafe(9)
    doc = {
        "token": token,
        "link": f"https://t.me/{bot_username}?start={token}",
        "channel_id": channel_id,
        "title": title,
        "members": 0,
        "requests": 0,
        "created_by": created_by,
        "created_at": utcnow(),
    }
    try:
        await db().link_info.insert_one(doc)
    except DuplicateKeyError:
        return await db().link_info.find_one({"channel_id": channel_id}), False
    return doc, True


async def get_by_token(token: str):
    return await db().link_info.find_one({"token": token})


async def record_use(token: str, user_id: int) -> None:
    try:
        await db().link_users.insert_one(
            {"token": token, "user_id": user_id, "first_used": utcnow()})
        new_member = 1
    except DuplicateKeyError:
        new_member = 0
    await db().link_info.update_one(
        {"token": token}, {"$inc": {"requests": 1, "members": new_member}})


async def delete_link(token: str) -> bool:
    result = await db().link_info.delete_one({"token": token})
    await db().link_users.delete_many({"token": token})
    return result.deleted_count == 1


async def count_links() -> int:
    return await db().link_info.count_documents({})


async def totals():
    """(unique members across links, temporary links requested)"""
    members = requests = 0
    async for doc in db().link_info.find({}, {"members": 1, "requests": 1}):
        members += doc.get("members", 0)
        requests += doc.get("requests", 0)
    return members, requests


async def get_page(page: int, size: int) -> list:
    cursor = db().link_info.find().sort("created_at", -1).skip(page * size).limit(size)
    return await cursor.to_list(length=size)
