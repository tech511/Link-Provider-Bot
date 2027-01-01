# handler/addch.py
"""/addch {channel id}: create the fixed link of a channel."""
from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from config import config
from database import link_info
from helper import tracker, ui
from helper.chats import resolve_channel
from helper.filters import IsStaff

router = Router(name="addch")
router.message.filter(F.chat.type == "private", IsStaff())


@router.message(Command("addch"))
async def addch(message: Message, command: CommandObject, state: FSMContext, bot: Bot):
    await state.clear()
    if not command.args:
        await ui.send(message, "Usage: /addch <code>-1001234567890</code>")
        return
    chat, error = await resolve_channel(bot, message, "can_invite_users", command.args)
    if error:
        await ui.send(message, f"❌ {error}")
        return
    me = await bot.me()
    doc, created = await link_info.create_link(
        chat.id, chat.title, me.username, message.from_user.id)
    if created and message.from_user.id == config.owner_id:
        tracker.new_link(bot, chat.title, chat.id, doc["link"])
    title = "✅ Fixed link created" if created else "ℹ️ This channel already has a link"
    await ui.send_photo(
        message,
        f"{title}\n<b>{ui.raw(chat.title)}</b>\n\n<code>{doc['link']}</code>",
        ui.kb([ui.btn("📋 Copy", copy=doc["link"]), ui.CLOSE]))
