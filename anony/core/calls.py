# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
from contextlib import suppress

from ntgcalls import (ConnectionNotFound, TelegramServerError,
                      RTMPStreamingUnsupported, ConnectionError,
                      TransportParseException)
from pyrogram.errors import (ChatSendMediaForbidden, ChatSendPhotosForbidden,
                             MessageIdInvalid)
from pyrogram.types import InputMediaPhoto, Message
from pytgcalls import PyTgCalls, exceptions, types
from pytgcalls.pytgcalls_session import PyTgCallsSession

from anony import (app, config, db, lang, logger,
                   queue, thumb, userbot, yt)
from anony.helpers import Media, Track, buttons


class TgCall(PyTgCalls):
    def __init__(self):
        self.clients = []
        self.autoplay_tasks: dict[int, asyncio.Task] = {}
        self.autoplay_retries: dict[int, int] = {}

    def cancel_autoplay(self, chat_id: int) -> None:
        task = self.autoplay_tasks.pop(chat_id, None)
        if task and task is not asyncio.current_task() and not task.done():
            task.cancel()

    async def pause(self, chat_id: int) -> bool:
        client = await db.get_assistant(chat_id)
        await db.playing(chat_id, paused=True)
        try:
            return await client.pause(chat_id)
        except (ConnectionNotFound, exceptions.NotInCallError):
            await self.stop(chat_id)

    async def resume(self, chat_id: int) -> bool:
        client = await db.get_assistant(chat_id)
        await db.playing(chat_id, paused=False)
        try:
            return await client.resume(chat_id)
        except (ConnectionNotFound, exceptions.NotInCallError):
            await self.stop(chat_id)

    async def stop(self, chat_id: int) -> None:
        self.cancel_autoplay(chat_id)
        self.autoplay_retries.pop(chat_id, None)
        client = await db.get_assistant(chat_id)
        queue.clear(chat_id)
        await db.remove_call(chat_id)
        await db.set_loop(chat_id, 0)

        try:
            await client.leave_call(chat_id, close=False)
        except Exception:
            pass


    async def play_media(
        self,
        chat_id: int,
        message: Message,
        media: Media | Track,
        seek_time: int = 0,
    ) -> None:
        if not seek_time:
            self.cancel_autoplay(chat_id)
            if isinstance(media, Track):
                queue.add_history(chat_id, media.id)
        client = await db.get_assistant(chat_id)
        _lang = await lang.get_lang(chat_id)
        _thumb = (
            await thumb.generate(media)
            if isinstance(media, Track)
            else config.DEFAULT_THUMB
        ) if config.THUMB_GEN else None

        if not media.file_path:
            await message.edit_text(_lang["error_no_file"].format(config.SUPPORT_CHAT))
            return await self.play_next(chat_id)

        stream = types.MediaStream(
            media_path=media.file_path,
            audio_parameters=types.AudioQuality.HIGH,
            video_parameters=types.VideoQuality.HD_720p,
            audio_flags=types.MediaStream.Flags.REQUIRED,
            video_flags=(
                types.MediaStream.Flags.AUTO_DETECT
                if media.video
                else types.MediaStream.Flags.IGNORE
            ),
            ffmpeg_parameters=f"-ss {seek_time}" if seek_time > 1 else None,
        )
        try:
            await client.play(
                chat_id=chat_id,
                stream=stream,
                config=types.GroupCallConfig(auto_start=False),
            )
            if not seek_time:
                media.time = 1
                self.autoplay_retries.pop(chat_id, None)
                await db.add_call(chat_id)
                text = _lang["play_media"].format(
                    media.url,
                    media.title,
                    media.duration,
                    media.user,
                )
                keyboard = buttons.controls(chat_id)
                try:
                    if _thumb:
                        await message.edit_media(
                            media=InputMediaPhoto(
                                media=_thumb,
                                caption=text,
                            ),
                            reply_markup=keyboard,
                        )
                    else:
                        await message.edit_text(text, reply_markup=keyboard)
                except (ChatSendMediaForbidden, ChatSendPhotosForbidden, MessageIdInvalid):
                    if _thumb:
                        sent = await app.send_photo(
                            chat_id=chat_id,
                            photo=_thumb,
                            caption=text,
                            reply_markup=keyboard,
                        )
                    else:
                        sent = await app.send_message(
                            chat_id=chat_id,
                            text=text,
                            reply_markup=keyboard,
                        )
                    media.message_id = sent.id
        except FileNotFoundError:
            await message.edit_text(_lang["error_no_file"].format(config.SUPPORT_CHAT))
            await self.play_next(chat_id)
        except exceptions.NoActiveGroupCall:
            await self.stop(chat_id)
            await message.edit_text(_lang["error_no_call"])
        except exceptions.NoAudioSourceFound:
            await message.edit_text(_lang["error_no_audio"])
            await self.play_next(chat_id)
        except (ConnectionError, ConnectionNotFound, TelegramServerError,
                TransportParseException, TimeoutError):
            await self.stop(chat_id)
            await message.edit_text(_lang["error_tg_server"])
        except RTMPStreamingUnsupported:
            await self.stop(chat_id)
            await message.edit_text(_lang["error_rtmp"])


    async def replay(self, chat_id: int) -> None:
        if not await db.get_call(chat_id):
            return

        media = queue.get_current(chat_id)
        _lang = await lang.get_lang(chat_id)
        msg = await app.send_message(chat_id=chat_id, text=_lang["play_again"])
        media.message_id = msg.id
        await self.play_media(chat_id, msg, media)


    async def autoplay_next(self, chat_id: int, last_media: Media | Track) -> None:
        if not isinstance(last_media, Track):
            return await self.stop(chat_id)
        if (task := self.autoplay_tasks.get(chat_id)) and task is not asyncio.current_task() and not task.done():
            return
        if chat_id not in self.autoplay_tasks and (cur := asyncio.current_task()):
            self.autoplay_tasks[chat_id] = cur

        msg = None
        chosen = None

        try:
            _lang = await lang.get_lang(chat_id)
            msg = await app.send_message(chat_id=chat_id, text=_lang["autoplay_fetching"])
            candidates = await yt.related(
                last_media.id, queue.get_history(chat_id), video=last_media.video
            )

            for track in candidates[:3]:
                if (
                    not await db.get_call(chat_id)
                    or not await db.get_autoplay(chat_id)
                    or queue.get_current(chat_id)
                ):
                    break
                track.user = _lang["autoplay_user"]
                track.file_path = await yt.download(track.id, video=track.video)
                if (
                    not await db.get_call(chat_id)
                    or not await db.get_autoplay(chat_id)
                    or queue.get_current(chat_id)
                ):
                    break
                if track.file_path:
                    queue.add(chat_id, track)
                    chosen = track
                    break

            if not chosen and (queued := queue.get_current(chat_id)) and queued.time == 0:
                with suppress(Exception):
                    if queued.message_id:
                        await app.delete_messages(
                            chat_id=chat_id,
                            message_ids=queued.message_id,
                            revoke=True,
                        )
                        queued.message_id = 0
                if not queued.file_path:
                    queued.file_path = await yt.download(queued.id, video=queued.video)
                if not await db.get_call(chat_id):
                    with suppress(Exception):
                        await msg.delete()
                    return
                if not queued.file_path:
                    if self.autoplay_tasks.get(chat_id) is asyncio.current_task():
                        self.autoplay_tasks.pop(chat_id, None)
                    if queue.get_next(chat_id, check=True):
                        await self.play_next(chat_id)
                    else:
                        await self.stop(chat_id)
                    with suppress(Exception):
                        await msg.edit_text(
                            _lang["error_no_file"].format(config.SUPPORT_CHAT)
                        )
                    return
                chosen = queued
        except asyncio.CancelledError:
            if msg:
                with suppress(Exception):
                    await msg.delete()
            raise
        except Exception:
            if self.autoplay_tasks.get(chat_id) is asyncio.current_task():
                self.autoplay_tasks.pop(chat_id, None)
            return await self.stop(chat_id)
        finally:
            if self.autoplay_tasks.get(chat_id) is asyncio.current_task():
                self.autoplay_tasks.pop(chat_id, None)

        if not await db.get_call(chat_id):
            if msg:
                with suppress(Exception):
                    await msg.delete()
            return

        if not chosen:
            if msg:
                with suppress(Exception):
                    if await db.get_autoplay(chat_id):
                        await msg.edit_text(_lang["autoplay_not_found"])
                    else:
                        await msg.delete()
            return await self.stop(chat_id)

        chosen.message_id = msg.id
        await self.play_media(chat_id, msg, chosen)


    async def play_next(self, chat_id: int) -> None:
        if (task := self.autoplay_tasks.get(chat_id)) and not task.done():
            return

        if loop := await db.get_loop(chat_id):
            await db.set_loop(chat_id, loop - 1)
            return await self.replay(chat_id)

        autoplay = await db.get_autoplay(chat_id)
        last_media = queue.get_current(chat_id)
        media = queue.get_next(chat_id)
        with suppress(Exception):
            if media.message_id:
                await app.delete_messages(
                    chat_id=chat_id,
                    message_ids=media.message_id,
                    revoke=True,
                )
                media.message_id = 0

        if not media:
            if (
                isinstance(last_media, Track)
                and await db.get_call(chat_id)
                and autoplay
            ):
                retries = self.autoplay_retries.get(chat_id, 0) if last_media.time == 0 else 0
                if retries < 2:
                    self.autoplay_retries[chat_id] = retries + (1 if last_media.time == 0 else 0)
                    task = asyncio.create_task(self.autoplay_next(chat_id, last_media))
                    self.autoplay_tasks[chat_id] = task
                    with suppress(asyncio.CancelledError):
                        await task
                    return
            return await self.stop(chat_id)

        _lang = await lang.get_lang(chat_id)
        msg = await app.send_message(chat_id=chat_id, text=_lang["play_next"])
        if not media.file_path:
            media.file_path = await yt.download(media.id, video=media.video)
            if not media.file_path:
                await self.play_next(chat_id)
                return await msg.edit_text(
                    _lang["error_no_file"].format(config.SUPPORT_CHAT)
                )

        media.message_id = msg.id
        await self.play_media(chat_id, msg, media)


    async def ping(self) -> float:
        pings = [client.ping for client in self.clients]
        return round(sum(pings) / len(pings), 2)


    async def decorators(self, client: PyTgCalls) -> None:
        @client.on_update()
        async def update_handler(_, update: types.Update) -> None:
            if isinstance(update, types.StreamEnded):
                if update.stream_type == types.StreamEnded.Type.AUDIO:
                    await self.play_next(update.chat_id)
            elif isinstance(update, types.ChatUpdate):
                if update.status in [
                    types.ChatUpdate.Status.KICKED,
                    types.ChatUpdate.Status.LEFT_GROUP,
                    types.ChatUpdate.Status.CLOSED_VOICE_CHAT,
                ]:
                    await self.stop(update.chat_id)
                    if update.status != types.ChatUpdate.Status.CLOSED_VOICE_CHAT:
                        queue.clear_history(update.chat_id)
                        db.autoplay.pop(update.chat_id, None)


    async def boot(self) -> None:
        PyTgCallsSession.notice_displayed = True
        for ub in userbot.clients:
            client = PyTgCalls(ub)
            await client.start()
            self.clients.append(client)
            await self.decorators(client)
        logger.info("PyTgCalls client(s) started.")
