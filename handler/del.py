# handler/del.py
"""/del {link} [more links]: delete fixed links."""
import re

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from database import link_info
from helper import ui
from helper.filters import IsStaff

router = Router(name="del")
router.message.filter(F.chat.type == "private", IsStaff())
TOKEN = re.compile(r"(?:^|start=)(L_[A-Za-z0-9_-]+)$")


@router.message(Command("del"))
async def delete(message: Message, command: CommandObject, state: FSMContext, bot: Bot):
    await state.clear()
    items = (command.args or "").split()
    if not items:
        await ui.send(message, "Usage: /del <code>https://t.me/bot?start=L_xxxx</code>")
        return
    removed, failed = [], 0
    for item in items[:20]:
        match = TOKEN.search(item)
        link = await link_info.get_by_token(match[1]) if match else None
        if link and await link_info.delete_link(link["token"]):
            removed.append(link["title"])
        else:
            failed += 1
    lines = [f"🗑 Deleted: {ui.raw(title)}" for title in removed]
    if failed:
        lines.append(f"❌ Not found or invalid: {failed}")
    if len(items) > 20:
        lines.append("Only the first 20 links were processed.")
    await ui.send(message, "\n".join(lines), ui.kb([ui.CLOSE]))
