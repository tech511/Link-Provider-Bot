# helper/filters.py
"""Roles and the ban gate."""
import time

from aiogram import BaseMiddleware
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from config import config
from database import ban_user, setting_info
from helper import ui


async def is_staff(user_id: int) -> bool:
    return user_id == config.owner_id or user_id in (await setting_info.get())["admins"]


class IsOwner(BaseFilter):
    async def __call__(self, event) -> bool:
        return bool(event.from_user) and event.from_user.id == config.owner_id


class IsStaff(BaseFilter):
    async def __call__(self, event) -> bool:
        return bool(event.from_user) and await is_staff(event.from_user.id)


class BanGate(BaseMiddleware):
    """Drops everything a banned user sends."""

    def __init__(self):
        self._warned = {}

    async def __call__(self, handler, event, data):
        user = event.from_user
        if not user or user.id == config.owner_id or not await ban_user.is_banned(user.id):
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            await ui.alert(event, "You are banned from this bot.")
        elif isinstance(event, Message) and event.chat.type == "private":
            if time.monotonic() - self._warned.get(user.id, -60) >= 60:
                self._warned[user.id] = time.monotonic()
                await ui.send(event, "⛔️ You are banned from this bot.")
        return None
