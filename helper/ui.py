# helper/ui.py
"""Tiny (small caps) text style plus shared buttons and message helpers."""
import logging
import random
import re
from html import escape
from pathlib import Path

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (CopyTextButton, FSInputFile, InlineKeyboardButton,
                           InlineKeyboardMarkup, InputMediaPhoto)

from config import config

_TINY = "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ"
_TABLE = str.maketrans("abcdefghijklmnopqrstuvwxyz" "ABCDEFGHIJKLMNOPQRSTUVWXYZ", _TINY * 2)
# Never restyle: user data, code, HTML tags/entities, links, commands, usernames.
_KEEP = re.compile(
    r"(\x02.*?\x03|<code>.*?</code>|<[^>]+>|&#?\w+;|https?://\S+|t\.me/\S+|(?<!\w)[/@]\w+)",
    re.DOTALL)
BANNER = Path(__file__).resolve().parent.parent / "assets" / "banner.jpg"
_file_ids = {}  # image -> Telegram file_id, so each one is uploaded only once
_last_image = None


def tiny(text: str) -> str:
    parts = _KEEP.split(text)
    for i in range(0, len(parts), 2):
        parts[i] = parts[i].translate(_TABLE)
    return "".join(parts).replace("\x02", "").replace("\x03", "")


def raw(value) -> str:
    """Wrap user data (names, titles, reasons) so tiny() leaves it unchanged."""
    clean = str(value).replace("\x02", "").replace("\x03", "")
    return f"\x02{escape(clean)}\x03"


def btn(text: str, data: str = None, url: str = None, copy: str = None) -> InlineKeyboardButton:
    if url:
        return InlineKeyboardButton(text=tiny(text), url=url)
    if copy:
        return InlineKeyboardButton(text=tiny(text), copy_text=CopyTextButton(text=copy))
    return InlineKeyboardButton(text=tiny(text), callback_data=data)


def kb(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[list(row) for row in rows if row])


CLOSE = btn("✖️ Close", "close")


def nav_row(prefix: str, page: int, pages: int) -> list:
    row = []
    if page > 0:
        row.append(btn("◀️ Previous", f"{prefix}:{page - 1}"))
    if page < pages - 1:
        row.append(btn("Next ▶️", f"{prefix}:{page + 1}"))
    return row


def bar(done: float, total: float, width: int = 12) -> str:
    ratio = min(1.0, done / total) if total else 0.0
    filled = round(ratio * width)
    return f"{'█' * filled}{'░' * (width - filled)} {ratio * 100:.1f}%"


async def send(message, text: str, markup=None):
    await message.answer(tiny(text), reply_markup=markup)


def _choices() -> list:
    """Images in random order, never starting with the one just shown. Banner is last."""
    images = list(config.images)
    random.shuffle(images)
    if len(images) > 1 and images[0] == _last_image:
        images.append(images.pop(0))
    return images + [BANNER]


def _media(image):
    return _file_ids.get(image) or (FSInputFile(image) if image == BANNER else image)


def _remember(image, message) -> None:
    global _last_image
    _last_image = image
    if getattr(message, "photo", None):
        _file_ids[image] = message.photo[-1].file_id


async def send_photo(message, text: str, markup=None):
    """Send text with a random image. A broken image is skipped. Returns the message."""
    for image in _choices():
        try:
            sent = await message.answer_photo(
                _media(image), caption=tiny(text), reply_markup=markup)
        except TelegramBadRequest as error:
            logging.warning("Image %s failed: %s", image, error)
            continue
        _remember(image, sent)
        return sent
    return await message.answer(tiny(text), reply_markup=markup)


async def edit(query, text: str, markup=None) -> None:
    """Update a screen. Photo screens also get a new random image."""
    message = query.message
    try:
        if not getattr(message, "photo", None):
            await message.edit_text(tiny(text), reply_markup=markup)
            return
        for image in _choices():
            try:
                result = await message.edit_media(
                    InputMediaPhoto(media=_media(image), caption=tiny(text)),
                    reply_markup=markup)
            except TelegramBadRequest as error:
                logging.warning("Image %s failed: %s", image, error)
                continue
            _remember(image, result)
            return
        await message.edit_caption(caption=tiny(text), reply_markup=markup)
    except TelegramBadRequest as error:
        if "not modified" not in str(error):
            logging.warning("Edit failed: %s", error)


async def alert(query, text: str = None) -> None:
    try:
        if text:
            await query.answer(tiny(text).replace("\x02", ""), show_alert=True)
        else:
            await query.answer()
    except TelegramBadRequest:
        pass  # callback expired
