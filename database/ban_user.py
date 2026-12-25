# database/ban_user.py
"""Banned users are kept apart from the normal user list."""
from pymongo.errors import DuplicateKeyError

from database import user_info
from database.mongodb import db, utcnow


async def is_banned(user_id: int) -> bool:
    return await db().ban_user.find_one({"user_id": user_id}, {"_id": 1}) is not None


async def ban(profile: dict, reason: str, banned_by: int) -> bool:
    """Move a user to ban_user. Returns False if already banned."""
    doc = {
        "user_id": profile["user_id"],
        "profile": {k: v for k, v in profile.items() if k != "_id"},
        "reason": reason,
        "banned_by": banned_by,
        "banned_at": utcnow(),
    }
    try:
        await db().ban_user.insert_one(doc)
    except DuplicateKeyError:
        return False
    await user_info.delete_user(profile["user_id"])
    return True


async def unban(user_id: int) -> bool:
    """Move the user back to user_info. Returns False if not banned."""
    doc = await db().ban_user.find_one({"user_id": user_id})
    if not doc:
        return False
    await user_info.restore_user(doc["profile"])
    await db().ban_user.delete_one({"user_id": user_id})
    return True


async def count_banned() -> int:
    return await db().ban_user.count_documents({})


async def get_page(page: int, size: int) -> list:
    cursor = db().ban_user.find().sort("banned_at", -1).skip(page * size).limit(size)
    return await cursor.to_list(length=size)
