# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
import io
import os
import aiohttp
from PIL import (Image, ImageDraw, ImageEnhance,
                 ImageFilter, ImageFont, ImageOps)

from anony import config
from anony.helpers import Track


class Thumbnail:
    def __init__(self):
        self.rect = (914, 514)
        self.fill = (255, 255, 255)
        self.mask = Image.new("L", self.rect, 0)
        ImageDraw.Draw(self.mask).rounded_rectangle((0, 0, *self.rect), radius=15, fill=255)
        self.font1 = ImageFont.truetype("anony/helpers/Raleway-Bold.ttf", 30)
        self.font2 = ImageFont.truetype("anony/helpers/Inter-Light.ttf", 30)
        self.session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        self.session = aiohttp.ClientSession()
    async def close(self) -> None:
        await self.session.close()

    def _render(self, data: bytes, song: Track, size: tuple[int, int], output: str) -> None:
        """Render the blurred/framed track thumbnail and save it to output."""
        thumb = Image.open(io.BytesIO(data)).convert("RGBA").resize(
            size, Image.Resampling.LANCZOS,
        )
        blur = thumb.filter(ImageFilter.GaussianBlur(25))
        image = ImageEnhance.Brightness(blur).enhance(.40)

        _rect = ImageOps.fit(
            thumb, self.rect,
            method=Image.LANCZOS, centering=(0.5, 0.5),
        )
        _rect.putalpha(self.mask)
        image.paste(_rect, (183, 30), _rect)

        draw = ImageDraw.Draw(image)
        draw.text(
            xy=(50, 560),
            text=f"{song.channel_name[:25]} | {song.view_count}",
            font=self.font2, fill=self.fill,
        )
        draw.text((50, 600), song.title[:50], font=self.font1, fill=self.fill)
        draw.text((40, 650), "0:01", font=self.font1)
        draw.line([(140, 670), (1160, 670)], fill=self.fill, width=5, joint="curve")
        draw.text((1185, 650), song.duration, font=self.font1, fill=self.fill)

        image.save(output)

    async def generate(self, song: Track, size=(1280, 720)) -> str:
        try:
            output = f"cache/{song.id}.png"
            if os.path.exists(output):
                return output

            async with self.session.get(song.thumbnail) as resp:
                data = await resp.read()
            await asyncio.to_thread(self._render, data, song, size, output)
            return output
        except Exception:
            return config.DEFAULT_THUMB
