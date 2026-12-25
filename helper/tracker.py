# helper/tracker.py
"""Log channel: new users. History channel: user tracking. DB channel: new fixed links."""
import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from database import setting_info
from database.mongodb import utcnow
from helper.ui import raw, tiny

_tasks = set()  # keep references so tasks are not garbage collected


async def _post(bot: Bot, key: str, text: str) -> None:
    try:
        channel = (await setting_info.get())[key]
        if channel:
            await bot.send_message(channel["id"], tiny(text))
    except TelegramAPIError as error:
        logging.warning("Could not post to %s: %s", key, error)
    except Exception:
        logging.exception("Tracker failed")


def _spawn(coro) -> None:
    task = asyncio.create_task(coro)
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def who(user) -> str:
    name = " ".join(filter(None, (user.first_name, user.last_name)))
    username = f"@{user.username}" if user.username else "—"
    return f"Name: {raw(name)}\nUsername: {username}\nID: <code>{user.id}</code>"


def new_user(bot: Bot, user) -> None:
    _spawn(_post(bot, "log_channel",
                 f"🆕 <b>New user</b>\n{who(user)}\n"
                 f"Language: {raw(user.language_code or '—')}\n"
                 f"Time: {utcnow():%Y-%m-%d %H:%M} UTC"))


def new_link(bot: Bot, title: str, channel_id: int, link: str) -> None:
    _spawn(_post(bot, "db_channel",
                 f"🗃 <b>New fixed link</b>\nChannel: {raw(title)}\n"
                 f"ID: <code>{channel_id}</code>\n\n<code>{link}</code>\n\n"
                 f"Time: {utcnow():%Y-%m-%d %H:%M} UTC"))


def history(bot: Bot, user, action: str, channel_title: str = None) -> None:
    where = f"\nChannel: {raw(channel_title)}" if channel_title else ""
    _spawn(_post(bot, "history_channel",
                 f"📜 <b>{action}</b>\n{who(user)}{where}\n"
                 f"Time: {utcnow():%Y-%m-%d %H:%M:%S} UTC"))
