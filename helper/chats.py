# helper/chats.py
"""Resolve a channel sent as an ID, @username or forwarded post."""
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message


async def resolve_channel(bot: Bot, message: Message, need: str, text: str = None):
    """Return (chat, None) or (None, error). `need` is an admin right of the bot."""
    origin = message.forward_origin
    if origin and origin.type == "channel":
        target = origin.chat.id
    else:
        target = (text if text is not None else message.text or "").strip()
        if target.startswith("-100") and target[1:].isdecimal() and len(target) <= 17:
            target = int(target)
        elif not (target.startswith("@") and len(target) > 4):
            return None, "Send a channel ID like <code>-1001234567890</code>."
    try:
        chat = await bot.get_chat(target)
        member = await bot.get_chat_member(chat.id, (await bot.me()).id)
    except TelegramAPIError:
        return None, "I cannot access that channel. Add me as an admin first."
    if chat.type != "channel":
        return None, "That chat is not a channel."
    if member.status != "administrator" or not getattr(member, need, False):
        right = "Invite Users via Link" if need == "can_invite_users" else "Post Messages"
        return None, f"I need admin rights with <b>{right}</b> there."
    return chat, None
