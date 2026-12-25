# handler/unban.py
"""/unban {user id} (owner only)."""
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from database import ban_user
from handler.ban import parse_id
from helper import ui
from helper.filters import IsOwner

router = Router(name="unban")
router.message.filter(F.chat.type == "private", IsOwner())


@router.message(Command("unban"))
async def unban(message: Message, command: CommandObject, state: FSMContext, bot: Bot):
    await state.clear()
    user_id = parse_id((command.args or "").strip())
    if user_id is None:
        await ui.send(message, "Usage: /unban <code>user_id</code>")
        return
    if not await ban_user.unban(user_id):
        await ui.send(message, "❌ This user is not banned.")
        return
    try:
        await bot.send_message(user_id, ui.tiny("✅ You have been unbanned."))
    except TelegramAPIError:
        pass
    await ui.send(message, f"✅ User <code>{user_id}</code> unbanned.")
