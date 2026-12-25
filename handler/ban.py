# handler/ban.py
"""/ban {user id} [reason] (owner only)."""
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from database import ban_user, user_info
from helper import ui
from helper.filters import IsOwner, is_staff

router = Router(name="ban")
router.message.filter(F.chat.type == "private", IsOwner())


def parse_id(text: str):
    return int(text) if text.isascii() and text.isdecimal() and len(text) <= 15 else None


@router.message(Command("ban"))
async def ban(message: Message, command: CommandObject, state: FSMContext, bot: Bot):
    await state.clear()
    parts = (command.args or "").split(maxsplit=1)
    user_id = parse_id(parts[0]) if parts else None
    if user_id is None:
        await ui.send(message, "Usage: /ban <code>user_id</code> <code>[reason]</code>")
        return
    reason = parts[1][:300] if len(parts) > 1 else "No reason given"
    if await ban_user.is_banned(user_id):
        await ui.send(message, "❌ This user is already banned.")
        return
    if await is_staff(user_id):
        await ui.send(message, "❌ You cannot ban the owner or an admin. Remove the admin first.")
        return
    profile = await user_info.get_user(user_id)
    if not profile:
        await ui.send(message, "❌ No such user in the database.")
        return
    if not await ban_user.ban(profile, reason, message.from_user.id):
        await ui.send(message, "❌ This user is already banned.")
        return
    note = ""
    try:
        await bot.send_message(user_id, ui.tiny(
            f"⛔️ You have been banned from this bot.\nReason: {ui.raw(reason)}"))
    except TelegramAPIError:
        note = "\nThe user could not be notified."
    await ui.send(message, f"✅ User <code>{user_id}</code> banned.\n"
                           f"Reason: {ui.raw(reason)}{note}")
