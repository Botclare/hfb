# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import io
import asyncio

from pyrogram import errors, filters, types

from anony import app, db, lang


broadcasting = asyncio.Lock()

@app.on_message(filters.command(["broadcast"]) & app.sudoers)
@lang.language()
async def _broadcast(_, message: types.Message):
    if not message.reply_to_message:
        return await message.reply_text(message.lang["gcast_usage"])

    if broadcasting.locked():
        return await message.reply_text(message.lang["gcast_active"])

    async with broadcasting:
        msg = message.reply_to_message
        copy = "-copy" in message.command
        count, ucount = 0, 0
        groups, users = set(), set()
        sent = await message.reply_text(message.lang["gcast_start"])

        if "-nochat" not in message.command:
            groups = set(await db.get_chats())
        if "-user" in message.command:
            users = set(await db.get_users())

        chats = list(groups | users)
        failed = []

        for chat in chats:
            for attempt in range(2):  # one retry after FloodWait
                try:
                    await (msg.copy(chat, reply_markup=msg.reply_markup) if copy else msg.forward(chat))
                    if chat in groups:
                        count += 1
                    else:
                        ucount += 1
                    await asyncio.sleep(0.2)
                    break
                except errors.FloodWait as fw:
                    await asyncio.sleep(fw.value + 10)
                except Exception as ex:
                    failed.append(f"{chat} - {ex}\n")
                    break

    text = message.lang["gcast_end"].format(count, ucount)
    if failed:
        with io.BytesIO("".join(failed).encode()) as f:
            f.name = "errors.txt"
            await message.reply_document(document=f, caption=text)

    await sent.edit_text(text)
