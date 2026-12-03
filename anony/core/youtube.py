# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import os
import re
import yt_dlp
import random
import asyncio
import aiohttp
from pathlib import Path

from py_yt import Playlist, VideosSearch
from py_yt.core.componenthandler import get_value
from py_yt.core.recommendations import RelatedVideosCore

from anony import config, logger
from anony.helpers import Track, utils


class DummyLogger:
    def debug(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass

class YouTube:
    def __init__(self):
        self.base = "https://www.youtube.com/watch?v="
        self.cookies = []
        self.checked = False
        self.cookie_dir = "anony/cookies"
        self.warned = False
        self.downloads: dict[str, asyncio.Task] = {}
        self.regex = re.compile(
            r"(https?://)?(www\.|m\.|music\.)?"
            r"(youtube\.com/(watch\?v=|shorts/|playlist\?list=)|youtu\.be/)"
            r"([A-Za-z0-9_-]{11}|PL[A-Za-z0-9_-]+)([&?][^\s]*)?"
        )
        self.iregex = re.compile(
            r"https?://(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)"
            r"(?!/(watch\?v=[A-Za-z0-9_-]{11}|shorts/[A-Za-z0-9_-]{11}"
            r"|playlist\?list=PL[A-Za-z0-9_-]+|[A-Za-z0-9_-]{11}))\S*"
        )

    def get_cookies(self):
        if not self.checked:
            self.cookies = [
                f"{self.cookie_dir}/{file}"
                for file in os.listdir(self.cookie_dir)
                if file.endswith(".txt")
            ]
            self.checked = True
        if not self.cookies:
            if not self.warned:
                self.warned = True
                logger.warning("Cookies are missing; downloads might fail.")
            return None
        return random.choice(self.cookies)

    async def save_cookies(self, urls: list[str]) -> None:
        logger.info("Saving cookies from urls...")
        async with aiohttp.ClientSession() as session:
            for url in urls:
                name = url.split("/")[-1]
                link = "https://batbin.me/raw/" + name
                async with session.get(link) as resp:
                    resp.raise_for_status()
                    with open(f"{self.cookie_dir}/{name}.txt", "wb") as fw:
                        fw.write(await resp.read())
        logger.info(f"Cookies saved in {self.cookie_dir}.")

    def valid(self, url: str) -> bool:
        return bool(re.match(self.regex, url))

    def invalid(self, url: str) -> bool:
        return bool(re.match(self.iregex, url))

    async def search(self, query: str, m_id: int, video: bool = False) -> Track | None:
        try:
            _search = VideosSearch(query, limit=1, with_live=False)
            results = await _search.next()
        except Exception:
            return None
        if results and results["result"]:
            data = results["result"][0]
            return Track(
                id=data.get("id"),
                channel_name=data.get("channel", {}).get("name"),
                duration=data.get("duration"),
                duration_sec=utils.to_seconds(data.get("duration")),
                message_id=m_id,
                title=data.get("title")[:25],
                thumbnail=data.get("thumbnails", [{}])[-1].get("url").split("?")[0],
                url=data.get("link"),
                view_count=data.get("viewCount", {}).get("short"),
                video=video,
            )
        return None

    async def playlist(self, limit: int, user: str, url: str, video: bool) -> list[Track | None]:
        tracks = []
        try:
            plist = await Playlist.get(url)
            for data in plist["videos"][:limit]:
                if not data.get("duration"):
                    continue
                track = Track(
                    id=data.get("id"),
                    channel_name=data.get("channel", {}).get("name", ""),
                    duration=data.get("duration"),
                    duration_sec=utils.to_seconds(data.get("duration")),
                    title=data.get("title")[:25],
                    thumbnail=data.get("thumbnails")[-1].get("url").split("?")[0],
                    url=data.get("link").split("&list=")[0],
                    user=user,
                    view_count="",
                    video=video,
                )
                tracks.append(track)
        except Exception:
            pass
        return tracks

    @staticmethod
    def _parse_lockups(source: dict | None) -> list[dict]:
        raw = (
            get_value(
                source,
                [
                    "contents",
                    "twoColumnWatchNextResults",
                    "secondaryResults",
                    "secondaryResults",
                    "results",
                ],
            )
            or get_value(
                source,
                [
                    "contents",
                    "singleColumnWatchNextResults",
                    "results",
                    "results",
                    "contents",
                ],
            )
            or []
        )
        lockups = []
        for el in raw:
            if not isinstance(el, dict):
                continue
            if lvm := el.get("lockupViewModel"):
                lockups.append(lvm)
            elif isinstance(sec := get_value(el, ["itemSectionRenderer", "contents"]), list):
                lockups.extend(
                    n["lockupViewModel"]
                    for n in sec
                    if isinstance(n, dict) and n.get("lockupViewModel")
                )

        items = []
        for lvm in lockups:
            if not isinstance(lvm, dict) or lvm.get("contentType") != "LOCKUP_CONTENT_TYPE_VIDEO":
                continue
            meta = get_value(lvm, ["metadata", "lockupMetadataViewModel"])
            rows = get_value(meta, ["metadata", "contentMetadataViewModel", "metadataRows"]) or []
            overlays = get_value(lvm, ["contentImage", "thumbnailViewModel", "overlays"]) or []
            duration = next(
                (
                    text
                    for ov in overlays
                    for b in (get_value(ov, ["thumbnailBottomOverlayViewModel", "badges"]) or [])
                    if (text := get_value(b, ["thumbnailBadgeViewModel", "text"]))
                ),
                None,
            )
            items.append(
                {
                    "type": "video",
                    "id": lvm.get("contentId"),
                    "title": get_value(meta, ["title", "content"]),
                    "duration": duration,
                    "thumbnails": get_value(
                        lvm, ["contentImage", "thumbnailViewModel", "image", "sources"]
                    )
                    or [{}],
                    "channel": {"name": get_value(rows, [0, "metadataParts", 0, "text", "content"])},
                    "viewCount": {"short": get_value(rows, [1, "metadataParts", 0, "text", "content"])},
                }
            )
        return items

    async def related(
        self, video_id: str, exclude: set[str], video: bool = False
    ) -> list[Track]:
        try:
            core = RelatedVideosCore(self.base + video_id, limit=20)
            results = await core.next()
        except Exception:
            return []

        seen = {video_id, *exclude}
        tracks = []
        entries = (results or {}).get("result") or self._parse_lockups(
            getattr(core, "responseSource", None)
        )
        for data in entries:
            if not isinstance(data, dict) or data.get("type") != "video":
                continue

            vid = data.get("id")
            duration = data.get("duration")
            if not vid or not duration or vid in seen:
                continue

            try:
                duration_sec = utils.to_seconds(duration)
            except ValueError:
                continue

            if not min(30, config.DURATION_LIMIT) <= duration_sec <= config.DURATION_LIMIT:
                continue

            seen.add(vid)
            thumbs = data.get("thumbnails") or [{}]
            thumb_url = ((thumbs[-1] or {}).get("url") or "").split("?")[0]
            tracks.append(
                Track(
                    id=vid,
                    channel_name=(data.get("channel") or {}).get("name") or "",
                    duration=duration,
                    duration_sec=duration_sec,
                    title=(data.get("title") or "Unknown")[:25],
                    thumbnail=thumb_url,
                    url=data.get("link") or (self.base + vid),
                    view_count=(data.get("viewCount") or {}).get("short"),
                    video=video,
                )
            )
        return tracks

    def cached_path(self, video_id: str, video: bool = False) -> str | None:
        exts = ("mp4",) if video else ("webm", "m4a", "opus")
        return next(
            (p for ext in exts if Path(p := f"downloads/{video_id}.{ext}").exists()),
            None,
        )

    async def download(self, video_id: str, video: bool = False) -> str | None:
        if cached := self.cached_path(video_id, video):
            return cached
        url = self.base + video_id

        cookie = self.get_cookies()
        base_opts = {
            "outtmpl": "downloads/%(id)s.%(ext)s",
            "quiet": True,
            "noplaylist": True,
            "geo_bypass": True,
            "no_warnings": True,
            "overwrites": False,
            "socket_timeout": 15,
            "logger": DummyLogger(),
            "cookiefile": cookie,
            "remote_components": ["ejs:github"],
        }

        if video:
            ydl_opts = {
                **base_opts,
                "format": "(bestvideo[height<=?720][width<=?1280][ext=mp4])+(bestaudio)",
                "merge_output_format": "mp4",
            }
        else:
            ydl_opts = {
                **base_opts,
                "format": "bestaudio[ext=webm][acodec=opus]/bestaudio",
            }

        def _download():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                try:
                    info = ydl.extract_info(url, download=True)
                    if not info:
                        return None
                    path = Path(ydl.prepare_filename(info))
                    if video:
                        path = path.with_suffix(".mp4")
                    return str(path) if path.exists() else None
                except (yt_dlp.utils.DownloadError, yt_dlp.utils.ExtractorError):
                    return None
                except Exception as ex:
                    logger.warning("Download failed: %s", ex)
                    return None

        key = f"{video_id}_{video}"
        if not (task := self.downloads.get(key)):
            task = self.downloads[key] = asyncio.create_task(asyncio.to_thread(_download))
            task.add_done_callback(lambda _: self.downloads.pop(key, None))
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout=60)
        except TimeoutError:
            logger.warning("Download timed out for %s", video_id)
            return None
