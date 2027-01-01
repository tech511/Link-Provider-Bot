# handler/show_links.py
"""/show_links: 7 fixed links per page."""
from math import ceil

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database import link_info
from helper import ui
from helper.filters import IsOwner

router = Router(name="show_links")
router.message.filter(F.chat.type == "private", IsOwner())
router.callback_query.filter(IsOwner())
SIZE = 7


async def view(page: int):
    total = await link_info.count_links()
    if not total:
        return "No links yet. Use /addch to create one.", ui.kb([ui.CLOSE])
    pages = ceil(total / SIZE)
    page = max(0, min(page, pages - 1))
    blocks = [
        f"<blockquote><b>{ui.raw(d['title'][:40])}</b>\n<code>{d['link']}</code>\n"
        f"Members: {d['members']} · {d['created_at']:%Y-%m-%d}</blockquote>"
        for d in await link_info.get_page(page, SIZE)
    ]
    text = f"🔗 <b>Links</b> — page {page + 1}/{pages}\n\n" + "\n".join(blocks)
    return text, ui.kb(ui.nav_row("links", page, pages), [ui.CLOSE])


@router.message(Command("show_links"))
async def show_links(message: Message, state: FSMContext):
    await state.clear()
    await ui.send_photo(message, *await view(0))


@router.callback_query(F.data.startswith("links:"))
async def turn_page(query: CallbackQuery):
    await ui.alert(query)
    await ui.edit(query, *await view(int(query.data.split(":")[1])))
