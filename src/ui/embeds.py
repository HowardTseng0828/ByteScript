from typing import Deque, Optional

import discord

from src.models.track import Track


EMBED_COLOR = discord.Color.from_rgb(46, 204, 113)


def format_duration(seconds: Optional[int]) -> str:
    if not seconds:
        return "?:??"
    minutes, sec = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{sec:02d}"
    return f"{minutes}:{sec:02d}"


def format_source(source: str) -> str:
    src = source.lower()
    if src == "unknown":
        return "\u672a\u77e5"
    if "spotify" in src:
        return "Spotify"
    if "soundcloud" in src:
        return "SoundCloud"
    if "youtube" in src or "yt" in src:
        return "YouTube"
    return source


def build_now_playing_embed(track: Track, queue_left: int) -> discord.Embed:
    embed = discord.Embed(
        title="\u6b63\u5728\u64ad\u653e",
        description=f"[{track.title}]({track.webpage_url or track.query})",
        color=EMBED_COLOR,
    )
    embed.add_field(name="\u6642\u9577", value=format_duration(track.duration), inline=True)
    embed.add_field(name="\u4f86\u6e90", value=format_source(track.source), inline=True)
    embed.add_field(name="\u5269\u9918\u6b4c\u66f2", value=str(queue_left), inline=True)
    embed.add_field(name="\u9ede\u6b4c\u8005", value=track.requester_mention, inline=False)

    author_name = f"\u9ede\u6b4c\u8005\uff1a{track.requester_name}"
    if track.requester_avatar_url:
        embed.set_author(name=author_name, icon_url=track.requester_avatar_url)
    else:
        embed.set_author(name=author_name)

    if track.cover_url:
        embed.set_thumbnail(url=track.cover_url)
    elif track.thumbnail_url:
        embed.set_thumbnail(url=track.thumbnail_url)

    if track.thumbnail_url and track.thumbnail_url != track.cover_url:
        embed.set_image(url=track.thumbnail_url)

    return embed


def build_queue_embed(current: Optional[Track], queue: Deque[Track]) -> discord.Embed:
    embed = discord.Embed(title="\u64ad\u653e\u4f47\u5217", color=EMBED_COLOR)

    if current:
        embed.add_field(
            name="\u76ee\u524d\u64ad\u653e",
            value=f"[{current.title}]({current.webpage_url or current.query}) ({format_duration(current.duration)})",
            inline=False,
        )

    if not queue:
        embed.description = "\u76ee\u524d\u6c92\u6709\u5f85\u64ad\u6b4c\u66f2\u3002"
        return embed

    lines = []
    for idx, track in enumerate(list(queue)[:10], start=1):
        lines.append(f"{idx}. {track.title} ({format_duration(track.duration)})")

    if len(queue) > 10:
        lines.append(f"...\u9084\u6709 {len(queue) - 10} \u9996")

    embed.add_field(name="\u5373\u5c07\u64ad\u653e", value="\n".join(lines), inline=False)
    return embed
