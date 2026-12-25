# database/setting_info.py
"""All bot settings live in one document."""
from database.mongodb import db

FSUB_LIMIT = 5
KEY = {"_id": "settings"}


async def get() -> dict:
    doc = await db().setting_info.find_one(KEY) or {}
    return {
        "fsub": doc.get("fsub", []),
        "log_channel": doc.get("log_channel"),
        "history_channel": doc.get("history_channel"),
        "db_channel": doc.get("db_channel"),
        "link_expiry": doc.get("link_expiry", 300),
        "admins": doc.get("admins", []),
    }


async def set_value(name: str, value) -> None:
    if name not in ("log_channel", "history_channel", "db_channel", "link_expiry"):
        raise ValueError("Unknown setting.")
    await db().setting_info.update_one(KEY, {"$set": {name: value}}, upsert=True)


async def add_fsub(channel: dict) -> str:
    """Return "ok", "exists" or "full"."""
    current = (await get())["fsub"]
    if any(c["id"] == channel["id"] for c in current):
        return "exists"
    if len(current) >= FSUB_LIMIT:
        return "full"
    await db().setting_info.update_one(KEY, {"$set": {"fsub": current + [channel]}}, upsert=True)
    return "ok"


async def remove_fsub(channel_id: int) -> None:
    await db().setting_info.update_one(KEY, {"$pull": {"fsub": {"id": channel_id}}})


async def add_admin(user_id: int) -> None:
    await db().setting_info.update_one(KEY, {"$addToSet": {"admins": user_id}}, upsert=True)


async def remove_admin(user_id: int) -> None:
    await db().setting_info.update_one(KEY, {"$pull": {"admins": user_id}})
