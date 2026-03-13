import asyncio
from collections import deque
from typing import Deque, Optional

import discord
from discord.ext import commands

from src.config import FFMPEG_EXECUTABLE, FFMPEG_OPTIONS
from src.models.track import Track
from src.services.extractor import extract_tracks_from_query, resolve_stream
from src.services.spotify import SpotifyResolver
from src.ui.embeds import build_now_playing_embed
from src.ui.music_controls import MusicControlsView


class GuildPlayer:
    def __init__(
        self,
        bot: commands.Bot,
        guild: discord.Guild,
        text_channel: discord.abc.Messageable,
        spotify: SpotifyResolver,
    ) -> None:
        self.bot = bot
        self.guild = guild
        self.text_channel = text_channel
        self.spotify = spotify

        self.queue: Deque[Track] = deque()
        self.history: list[Track] = []
        self.current: Optional[Track] = None
        self.forced_next: Optional[Track] = None
        self.skip_history_once = False
        self.lock = asyncio.Lock()

    @property
    def voice_client(self) -> Optional[discord.VoiceClient]:
        return self.guild.voice_client

    async def connect(self, channel: discord.VoiceChannel) -> None:
        vc = self.voice_client
        if vc and vc.channel and vc.channel.id == channel.id:
            return

        if vc and vc.channel and vc.channel.id != channel.id:
            try:
                await vc.move_to(channel)
                return
            except Exception:
                # Fall back to a clean reconnect when move fails.
                await vc.disconnect(force=True)
                await asyncio.sleep(0.5)
        elif vc and not vc.channel:
            await vc.disconnect(force=True)
            await asyncio.sleep(0.5)

        last_exc: Exception | None = None
        for attempt in range(1, 4):
            try:
                await channel.connect(timeout=20.0, reconnect=True, self_deaf=True)
                return
            except Exception as exc:
                last_exc = exc
                if attempt < 3:
                    await asyncio.sleep(1.0 * attempt)

        raise RuntimeError(
            "\u8a9e\u97f3\u9023\u7dda\u903e\u6642\uff08\u8acb\u6aa2\u67e5 VPN/\u9632\u706b\u7246/\u7db2\u8def\u662f\u5426\u5c01\u9396 UDP\uff09"
        ) from last_exc

    async def enqueue(self, query: str, requester: discord.abc.User) -> list[Track]:
        if SpotifyResolver.is_spotify_url(query):
            if not self.spotify.enabled:
                raise RuntimeError(
                    "\u5c1a\u672a\u8a2d\u5b9a Spotify \u529f\u80fd\uff0c\u8acb\u5728 .env \u8a2d\u5b9a "
                    "SPOTIFY_CLIENT_ID \u8207 SPOTIFY_CLIENT_SECRET\u3002"
                )
            tracks = await self.spotify.resolve_spotify_url(query, requester)
        else:
            tracks = await extract_tracks_from_query(query, requester)

        for track in tracks:
            self.queue.append(track)
        return tracks

    async def start_if_idle(self) -> None:
        vc = self.voice_client
        if not vc:
            return
        if vc.is_playing() or vc.is_paused():
            return
        if self.current is None and self.queue:
            await self.play_next(auto=False)

    async def skip(self) -> bool:
        vc = self.voice_client
        if not vc or (not vc.is_playing() and not vc.is_paused()):
            return False
        vc.stop()
        return True

    async def play_previous(self) -> bool:
        vc = self.voice_client
        if not self.history:
            return False

        if self.current:
            self.queue.appendleft(self.current)

        self.forced_next = self.history.pop()
        self.skip_history_once = True

        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
        else:
            await self.play_next(auto=False)
        return True

    async def stop(self, disconnect: bool = False) -> None:
        self.queue.clear()
        self.history.clear()
        self.current = None
        self.forced_next = None
        self.skip_history_once = False

        vc = self.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
        if disconnect and vc:
            await vc.disconnect(force=True)

    async def play_next(self, auto: bool = True) -> None:
        vc = self.voice_client
        if not vc:
            return

        async with self.lock:
            if auto and self.current and not self.skip_history_once:
                self.history.append(self.current)
            self.skip_history_once = False

            track = self.forced_next
            self.forced_next = None
            if not track and self.queue:
                track = self.queue.popleft()

            while track:
                self.current = track
                try:
                    stream_url = await resolve_stream(track)
                    audio = await discord.FFmpegOpusAudio.from_probe(
                        stream_url,
                        method="fallback",
                        executable=FFMPEG_EXECUTABLE,
                        **FFMPEG_OPTIONS,
                    )

                    def after_play(error: Optional[Exception]) -> None:
                        if error:
                            print(f"\u64ad\u653e\u932f\u8aa4: {error}")
                        future = asyncio.run_coroutine_threadsafe(self.play_next(auto=True), self.bot.loop)

                        def _done(done_future: asyncio.Future) -> None:
                            exc = done_future.exception()
                            if exc:
                                print(f"\u4f47\u5217\u56de\u547c\u932f\u8aa4: {exc}")

                        future.add_done_callback(_done)

                    vc.play(audio, after=after_play)
                    await self.send_now_playing(track)
                    return
                except Exception as exc:
                    await self.safe_send(
                        f"\u6b4c\u66f2 `{track.title}` \u64ad\u653e\u5931\u6557\uff0c\u5df2\u81ea\u52d5\u8df3\u904e\uff1a{exc}"
                    )
                    if self.queue:
                        track = self.queue.popleft()
                        continue
                    self.current = None
                    await self.safe_send("\u64ad\u653e\u6e05\u55ae\u5df2\u64ad\u653e\u5b8c\u7562\u3002")
                    return

            self.current = None
            await self.safe_send("\u64ad\u653e\u6e05\u55ae\u5df2\u64ad\u653e\u5b8c\u7562\u3002")

    async def send_now_playing(self, track: Track) -> None:
        embed = build_now_playing_embed(track, queue_left=len(self.queue))
        view = MusicControlsView(self)
        await self.text_channel.send(embed=embed, view=view)

    async def safe_send(self, text: str) -> None:
        try:
            await self.text_channel.send(text)
        except discord.HTTPException:
            pass


class PlayerRegistry:
    def __init__(self, bot: commands.Bot, spotify: SpotifyResolver) -> None:
        self.bot = bot
        self.spotify = spotify
        self.players: dict[int, GuildPlayer] = {}

    def get_or_create(self, guild: discord.Guild, text_channel: discord.abc.Messageable) -> GuildPlayer:
        player = self.players.get(guild.id)
        if not player:
            player = GuildPlayer(self.bot, guild, text_channel, self.spotify)
            self.players[guild.id] = player
        else:
            player.text_channel = text_channel
        return player
