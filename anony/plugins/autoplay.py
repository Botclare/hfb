# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import app, db, lang
from anony.helpers import can_manage_vc


@app.on_message(filters.command(["autoplay"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _autoplay(_, m: types.Message):
    chat_id = m.chat.id
    if len(m.command) < 2:
        enable = not await db.get_autoplay(chat_id)
    elif m.command[1].lower() in ("on", "enable"):
        enable = True
    elif m.command[1].lower() in ("off", "disable"):
        enable = False
    else:
        return await m.reply_text(m.lang["autoplay_usage"])

    await db.set_autoplay(chat_id, enable)
    key = "autoplay_on" if enable else "autoplay_off"
    await m.reply_text(m.lang[key].format(m.from_user.mention))
