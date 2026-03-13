import asyncio
import re
from typing import Optional

import discord
import yt_dlp
from yt_dlp.utils import DownloadError

from src.config import MAX_PLAYLIST_TRACKS, YTDL_OPTIONS
from src.models.track import Track


URL_RE = re.compile(r"^https?://", re.IGNORECASE)


class SilentYTDLLogger:
    # yt-dlp will call these methods if logger is provided.
    def debug(self, _msg: str) -> None:
        return

    def warning(self, _msg: str) -> None:
        return

    def error(self, _msg: str) -> None:
        return


def is_url(text: str) -> bool:
    return bool(URL_RE.match(text.strip()))


def normalize_entry_url(entry: dict, fallback: str) -> str:
    webpage_url = entry.get("webpage_url") or entry.get("original_url") or entry.get("url")
    if webpage_url and is_url(str(webpage_url)):
        return str(webpage_url)

    extractor = (entry.get("extractor") or entry.get("extractor_key") or "").lower()
    video_id = entry.get("id")
    if video_id and "youtube" in extractor:
        return f"https://www.youtube.com/watch?v={video_id}"

    return fallback


def ytdl_extract_sync(query: str) -> dict:
    options = dict(YTDL_OPTIONS)
    options["ignoreerrors"] = True
    options["logger"] = SilentYTDLLogger()

    with yt_dlp.YoutubeDL(options) as ytdl_client:
        try:
            return ytdl_client.extract_info(query, download=False)
        except DownloadError as exc:
            msg = str(exc)
            if "This video is not available" in msg:
                raise RuntimeError("這首歌曲目前無法在 YouTube 播放。") from exc
            raise RuntimeError(f"來源解析失敗：{msg}") from exc


async def ytdl_extract(query: str) -> dict:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: ytdl_extract_sync(query))


def _track_from_entry(entry: dict, query: str, requester: discord.abc.User) -> Track:
    title = entry.get("title") or "\u672a\u77e5\u6a19\u984c"
    webpage_url = normalize_entry_url(entry, query)
    thumbnail = entry.get("thumbnail")
    source = entry.get("extractor") or entry.get("extractor_key") or "unknown"
    return Track.create(
        query=webpage_url or f"ytsearch1:{title}",
        title=title,
        requester=requester,
        source=str(source),
        webpage_url=webpage_url,
        duration=entry.get("duration"),
        cover_url=thumbnail,
        thumbnail_url=thumbnail,
    )


async def extract_tracks_from_query(query: str, requester: discord.abc.User) -> list[Track]:
    info = await ytdl_extract(query)
    tracks: list[Track] = []

    if "entries" in info:
        entries = [entry for entry in info["entries"] if entry]
        if not is_url(query) and entries:
            entries = [entries[0]]
        if is_url(query):
            entries = entries[:MAX_PLAYLIST_TRACKS]
        for entry in entries:
            tracks.append(_track_from_entry(entry, query, requester))
        return tracks

    tracks.append(_track_from_entry(info, query, requester))
    return tracks


async def resolve_stream(track: Track) -> str:
    info = await ytdl_extract(track.query)
    if "entries" in info:
        info = next((entry for entry in info["entries"] if entry), None)
    if not info:
        raise RuntimeError("\u627e\u4e0d\u5230\u53ef\u64ad\u653e\u4f86\u6e90\u3002")

    stream_url: Optional[str] = info.get("url")
    if not stream_url:
        raise RuntimeError("\u7f3a\u5c11\u53ef\u64ad\u653e\u4e32\u6d41\u7db2\u5740\u3002")

    track.title = info.get("title") or track.title
    track.duration = info.get("duration") or track.duration
    track.thumbnail_url = info.get("thumbnail") or track.thumbnail_url
    track.webpage_url = info.get("webpage_url") or track.webpage_url
    if not track.cover_url:
        track.cover_url = track.thumbnail_url
    return stream_url
