# helper/fsub.py
"""Force-subscribe check."""
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from database import setting_info


async def missing_channels(bot: Bot, user_id: int) -> list:
    """Channels the user still has to join.

    A channel the bot can no longer check is skipped, so one broken channel
    does not lock everybody out.
    """
    missing = []
    for channel in (await setting_info.get())["fsub"]:
        try:
            member = await bot.get_chat_member(channel["id"], user_id)
        except TelegramAPIError as error:
            logging.warning("Force-sub check failed for %s: %s", channel["id"], error)
            continue
        joined = member.status in ("creator", "administrator", "member") or (
            member.status == "restricted" and member.is_member)
        if not joined:
            missing.append(channel)
    return missing
