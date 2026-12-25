# database/user_info.py
from database.mongodb import db, utcnow


async def save_user(user) -> bool:
    """Insert or refresh a Telegram user. Returns True if the user is new."""
    now = utcnow()
    result = await db().user_info.update_one(
        {"user_id": user.id},
        {
            "$set": {
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": user.username,
                "language_code": user.language_code,
                "is_premium": bool(user.is_premium),
                "last_seen": now,
            },
            "$setOnInsert": {"joined_at": now},
        },
        upsert=True,
    )
    return result.upserted_id is not None


async def get_user(user_id: int):
    return await db().user_info.find_one({"user_id": user_id})


async def count_users() -> int:
    return await db().user_info.count_documents({})


async def get_page(page: int, size: int) -> list:
    cursor = db().user_info.find().sort("joined_at", -1).skip(page * size).limit(size)
    return await cursor.to_list(length=size)


async def all_ids() -> list:
    cursor = db().user_info.find({}, {"user_id": 1})
    return [doc["user_id"] async for doc in cursor]


async def delete_user(user_id: int) -> None:
    await db().user_info.delete_one({"user_id": user_id})


async def restore_user(profile: dict) -> None:
    profile = {k: v for k, v in profile.items() if k != "_id"}
    profile.setdefault("joined_at", utcnow())
    await db().user_info.update_one(
        {"user_id": profile["user_id"]}, {"$set": profile}, upsert=True)
